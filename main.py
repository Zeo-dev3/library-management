import json
import os
import time
import sys
import hashlib
import re
from datetime import datetime, timedelta

DB_FILE = "perpus_db.json"
DENDA_PER_HARI = 5000
DURASI_PINJAM_DEFAULT = 7
MAX_BORROW_PER_USER = 5
MAX_FINE_PER_BOOK = 1000000
LOGIN_MAX_ATTEMPTS = 5
LOGIN_LOCK_SECONDS = 60

def format_rupiah(amount: int) -> str:
    try:
        amount = int(amount)
    except:
        amount = 0
    s = f"{amount:,}".replace(',', '.')
    return f"Rp{s}"

def is_valid_isbn(isbn: str) -> bool:
    if not isinstance(isbn, str):
        return False
    isbn_clean = isbn.replace('-', '').strip()
    return isbn_clean.isdigit() and 8 <= len(isbn_clean) <= 13

def safe_int(v, default=0):
    try:
        return int(v)
    except:
        return default

class Theme:
    PRIMARY = '\033[94m'
    SUCCESS = '\033[92m'
    WARNING = '\033[93m'
    ERROR   = '\033[91m'
    MUTED   = '\033[90m'
    BOLD    = '\033[1m'
    RESET   = '\033[0m'

    @staticmethod
    def clear():
        os.system('cls' if os.name == 'nt' else 'clear')

    @staticmethod
    def header(subtitle=""):
        Theme.clear()
        print(f"\n{Theme.BOLD}LIBRARY MANAGEMENT SYSTEM{Theme.RESET}")
        if subtitle:
            print(f"{Theme.PRIMARY}{subtitle.upper()}{Theme.RESET}")
        print(f"{Theme.MUTED}─" * 60 + f"{Theme.RESET}")

    @staticmethod
    def print_menu(options):
        print("")
        for key, label in options.items():
            print(f"  {Theme.MUTED}[{key}]{Theme.RESET}  {label}")
        print("")

    @staticmethod
    def table(headers, rows):
        if not rows:
            print(f"\n  {Theme.MUTED}No data available.{Theme.RESET}\n")
            return
        widths = [len(h) for h in headers]
        for row in rows:
            for i, cell in enumerate(row):
                widths[i] = max(widths[i], len(str(cell)))
        widths = [w + 2 for w in widths]
        row_format = "".join([f"{{:<{w}}}" for w in widths])
        print("")
        print(f"{Theme.BOLD}{row_format.format(*headers)}{Theme.RESET}")
        print(f"{Theme.MUTED}{'-' * sum(widths)}{Theme.RESET}")
        for row in rows:
            clean_row = [re.sub(r'\033\[[0-9;]*m', '', str(r)) for r in row]
            print(row_format.format(*clean_row)) 
        print("")

    @staticmethod
    def input(label):
        return input(f"{Theme.PRIMARY}➜ {Theme.RESET}{label}: ")

    @staticmethod
    def status(msg, type="info"):
        if type == "success":
            print(f"\n  {Theme.SUCCESS}✔ {msg}{Theme.RESET}")
        elif type == "error":
            print(f"\n  {Theme.ERROR}✖ {msg}{Theme.RESET}")
        else:
            print(f"\n  {Theme.PRIMARY}ℹ {msg}{Theme.RESET}")
        time.sleep(1)

class Buku:
    def __init__(self, isbn, judul, penulis, stok, dipinjam=0):
        self.isbn = isbn
        self.judul = judul
        self.penulis = penulis
        self.stok = int(stok)
        self.dipinjam = int(dipinjam)

    @property
    def status_display(self):
        if self.stok > 0:
            return f"{Theme.SUCCESS}Available{Theme.RESET}"
        return f"{Theme.MUTED}Out of Stock{Theme.RESET}"

    def to_dict(self):
        return {
            "isbn": self.isbn,
            "judul": self.judul,
            "penulis": self.penulis,
            "stok": self.stok,
            "dipinjam": self.dipinjam
        }

    def adjust_stock(self, delta):
        self.stok = max(0, self.stok + int(delta))

class Database:
    def __init__(self):
        self.data = {"users": [], "buku": [], "transaksi": []}
        self.load()

    def load(self):
        if os.path.exists(DB_FILE):
            try:
                with open(DB_FILE, 'r') as f:
                    raw = json.load(f)
                    self.data['users'] = raw.get('users', [])
                    self.data['transaksi'] = raw.get('transaksi', [])
                    self.data['buku'] = [Buku(**b) for b in raw.get('buku', [])]
            except:
                try:
                    ts = int(time.time())
                    os.rename(DB_FILE, f"{DB_FILE}.bak.{ts}")
                except:
                    pass
                self.save()
        else:
            self.save()

    def save(self):
        save_payload = {
            "users": self.data['users'],
            "transaksi": self.data['transaksi'],
            "buku": [b.to_dict() for b in self.data['buku']]
        }
        with open(DB_FILE, 'w') as f:
            json.dump(save_payload, f, indent=4)

class LibrarySystem:
    def __init__(self):
        self.db = Database()
        self.user = None
        self.login_attempts = {}

    def _check_lock(self, username):
        info = self.login_attempts.get(username)
        if not info:
            return False
        count, first_ts = info
        if count >= LOGIN_MAX_ATTEMPTS and (time.time() - first_ts) < LOGIN_LOCK_SECONDS:
            return True
        if (time.time() - first_ts) >= LOGIN_LOCK_SECONDS:
            self.login_attempts.pop(username, None)
            return False
        return False

    def _record_failed_login(self, username):
        info = self.login_attempts.get(username)
        if not info:
            self.login_attempts[username] = [1, time.time()]
        else:
            info[0] += 1

    def login(self, username, password):
        if self._check_lock(username):
            return False, f"Too many attempts. Try again after {LOGIN_LOCK_SECONDS} seconds"
        hashed = hashlib.sha256(password.encode()).hexdigest()
        for u in self.db.data['users']:
            if u['username'] == username and u['password'] == hashed:
                self.user = u
                self.login_attempts.pop(username, None)
                return True, f"Welcome back, {u['nama']}"
        self._record_failed_login(username)
        return False, "Invalid credentials"

    def register(self, username, password, nama, role):
        if not re.match(r'^[A-Za-z0-9_\-]{3,20}$', username):
            return False, "Username must be 3-20 chars, alphanumeric/_/-"
        if any(u['username'] == username for u in self.db.data['users']):
            return False, "Username taken"
        if len(password) < 6:
            return False, "Password must be at least 6 characters"
        uid = f"{'ADM' if role=='Pustakawan' else 'MEM'}{len(self.db.data['users'])+1:03d}"
        self.db.data['users'].append({
            "id": uid, "username": username, 
            "password": hashlib.sha256(password.encode()).hexdigest(),
            "nama": nama, "role": role
        })
        self.db.save()
        return True, "Account created successfully"

    def add_book(self, isbn, judul, penulis, stok):
        if not is_valid_isbn(isbn):
            return "Invalid ISBN format"
        stok = safe_int(stok, 0)
        stok = max(0, stok)
        for b in self.db.data['buku']:
            if b.isbn == isbn:
                b.adjust_stock(stok)
                self.db.save()
                return f"Stock updated for '{judul}'"
        self.db.data['buku'].append(Buku(isbn, judul, penulis, stok))
        self.db.save()
        return "New book added to catalog"

    def find_books(self, keyword):
        k = (keyword or '').strip()
        if not k:
            return []
        exact_isbn = next((b for b in self.db.data['buku'] if b.isbn == k), None)
        if exact_isbn:
            return [exact_isbn]
        klow = k.lower()
        matches = [b for b in self.db.data['buku'] if klow in b.judul.lower() or klow in b.penulis.lower()]
        return matches

    def borrow_book(self, keyword):
        if not self.user:
            return False, "Auth required"
        user_active = [t for t in self.db.data['transaksi'] if t['id_user'] == self.user['id'] and t['status'] == "Active"]
        if len(user_active) >= MAX_BORROW_PER_USER:
            return False, f"Borrow limit reached ({MAX_BORROW_PER_USER} books)"
        matches = self.find_books(keyword)
        if not matches:
            return False, "Book not found"
        if len(matches) > 1:
            suggestions = ', '.join([f"{m.isbn} ({m.judul[:30]})" for m in matches])
            return False, f"Multiple matches found. Try one of: {suggestions}"
        target = matches[0]
        if target.stok < 1:
            return False, "Out of stock"
        active = [t for t in self.db.data['transaksi'] if t['id_user'] == self.user['id'] and t['isbn'] == target.isbn and t['status'] == "Active"]
        if active:
            return False, "Already borrowed this book"
        now = datetime.now()
        trx = {
            "id": f"TRX{int(time.time())}",
            "id_user": self.user['id'],
            "user_name": self.user['nama'],
            "isbn": target.isbn,
            "title": target.judul,
            "date_borrow": now.strftime("%Y-%m-%d"),
            "date_due": (now + timedelta(days=DURASI_PINJAM_DEFAULT)).strftime("%Y-%m-%d"),
            "status": "Active"
        }
        target.stok -= 1
        target.dipinjam += 1
        self.db.data['transaksi'].append(trx)
        self.db.save()
        return True, f"Borrowed '{target.judul}'"

    def return_book(self, trx_id):
        if not self.user:
            return False, "Auth required"
        trx = next((t for t in self.db.data['transaksi'] if t['id'] == trx_id), None)
        if not trx:
            return False, "Transaction ID not found"
        if trx.get('status') == "Returned":
            return False, "Already returned"
        if self.user['role'] == "Anggota" and trx['id_user'] != self.user['id']:
            return False, "Access denied"
        try:
            due = datetime.strptime(trx['date_due'], "%Y-%m-%d")
        except:
            due = datetime.now()
        overdue_days = (datetime.now() - due).days
        fine = overdue_days * DENDA_PER_HARI if overdue_days > 0 else 0
        if fine > MAX_FINE_PER_BOOK:
            fine = MAX_FINE_PER_BOOK
        trx['status'] = "Returned"
        trx['date_return'] = datetime.now().strftime("%Y-%m-%d")
        trx['fine'] = fine
        book = next((b for b in self.db.data['buku'] if b.isbn == trx['isbn']), None)
        if book:
            book.stok += 1
            book.dipinjam = max(0, book.dipinjam - 1)
        self.db.save()
        msg = f"Fine amount: {format_rupiah(fine)}" if fine > 0 else "No fine applied"
        return True, f"Return processed. {msg}"

    def edit_book(self, isbn, title=None, author=None, stock=None):
        book = next((b for b in self.db.data['buku'] if b.isbn == isbn), None)
        if not book:
            return False, "Book not found"
        if title:
            book.judul = title
        if author:
            book.penulis = author
        if stock is not None:
            book.stok = max(0, safe_int(stock, book.stok))
        self.db.save()
        return True, "Book updated"

    def delete_book(self, isbn):
        idx = next((i for i, b in enumerate(self.db.data['buku']) if b.isbn == isbn), None)
        if idx is None:
            return False, "Book not found"
        active = [t for t in self.db.data['transaksi'] if t['isbn'] == isbn and t['status'] == "Active"]
        if active:
            return False, "Cannot delete: active loans exist for this book"
        self.db.data['buku'].pop(idx)
        self.db.save()
        return True, "Book removed"

class App:
    def __init__(self):
        self.sys = LibrarySystem()

    def run(self):
        while True:
            Theme.header("Authentication")
            Theme.print_menu({"1": "Login", "2": "Register", "0": "Exit"})
            ch = input("Select action: ")
            if ch == "1": self.view_login()
            elif ch == "2": self.view_register()
            elif ch == "0": sys.exit()

    def view_login(self):
        Theme.header("Login")
        u = Theme.input("Username")
        p = Theme.input("Password")
        ok, msg = self.sys.login(u, p)
        if ok:
            Theme.status(msg, "success")
            if self.sys.user['role'] == "Pustakawan": self.dashboard_admin()
            else: self.dashboard_member()
        else:
            Theme.status(msg, "error")

    def view_register(self):
        Theme.header("New Account")
        u = Theme.input("Username")
        p = Theme.input("Password")
        p2 = Theme.input("Confirm Password")
        if p != p2:
            Theme.status("Passwords do not match", "error")
            return
        n = Theme.input("Full Name")
        print(f"\n{Theme.MUTED}Role Selection:{Theme.RESET} [1] Librarian  [2] Member")
        r = "Pustakawan" if input("Select: ") == "1" else "Anggota"
        ok, msg = self.sys.register(u, p, n, r)
        Theme.status(msg, "success" if ok else "error")

    def dashboard_admin(self):
        while True:
            Theme.header(f"Admin Dashboard • {self.sys.user['nama']}")
            Theme.print_menu({
                "1": "Add Book Inventory",
                "2": "Catalog View",
                "3": "All Transactions",
                "4": "Edit / Delete Book",
                "0": "Logout"
            })
            ch = input("Navigate: ")
            if ch == "1":
                Theme.header("Inventory Management")
                i = Theme.input("ISBN")
                j = Theme.input("Title")
                a = Theme.input("Author")
                try:
                    s = int(Theme.input("Stock Qty"))
                    msg = self.sys.add_book(i, j, a, s)
                    Theme.status(msg, "success" if msg.startswith(('New book', 'Stock updated')) else "error")
                except:
                    Theme.status("Invalid quantity", "error")
            elif ch == "2": self.render_catalog()
            elif ch == "3":
                Theme.header("Transaction Logs")
                data = []
                for t in self.sys.db.data['transaksi']:
                    st = f"{Theme.SUCCESS}Done{Theme.RESET}" if t['status'] == "Returned" else f"{Theme.WARNING}Active{Theme.RESET}"
                    data.append([t['id'], t['user_name'], t['title'][:20], t.get('date_due',''), st])
                Theme.table(["ID", "Borrower", "Book", "Due Date", "Status"], data)
                input("\nPress Enter...")
            elif ch == "4":
                Theme.header("Edit/Delete Book")
                self.render_catalog()
                isbn = Theme.input("ISBN to edit/delete (exact)")
                print("[1] Edit  [2] Delete  [0] Cancel")
                act = input("Select: ")
                if act == "1":
                    title = Theme.input("New Title (leave blank to keep)")
                    author = Theme.input("New Author (leave blank to keep)")
                    stock_in = Theme.input("New Stock (leave blank to keep)")
                    stock = None if stock_in.strip()=='' else stock_in
                    ok, msg = self.sys.edit_book(isbn, title or None, author or None, stock)
                    Theme.status(msg, "success" if ok else "error")
                elif act == "2":
                    ok, msg = self.sys.delete_book(isbn)
                    Theme.status(msg, "success" if ok else "error")
            elif ch == "0": break

    def dashboard_member(self):
        while True:
            Theme.header(f"Member Area • {self.sys.user['nama']}")
            Theme.print_menu({
                "1": "Browse Catalog",
                "2": "Borrow Book",
                "3": "Return Book",
                "4": "My Loans",
                "0": "Logout"
            })
            ch = input("Navigate: ")
            if ch == "1": self.render_catalog()
            elif ch == "2":
                Theme.header("Borrowing")
                k = Theme.input("Search (Title/ISBN)")
                ok, msg = self.sys.borrow_book(k)
                Theme.status(msg, "success" if ok else "error")
            elif ch == "3":
                Theme.header("Returning")
                tid = Theme.input("Transaction ID")
                ok, msg = self.sys.return_book(tid)
                Theme.status(msg, "success" if ok else "error")
            elif ch == "4":
                Theme.header("Active Loans")
                data = []
                uid = self.sys.user['id']
                for t in self.sys.db.data['transaksi']:
                    if t['id_user'] == uid:
                        st = f"{Theme.SUCCESS}Returned{Theme.RESET}" if t['status'] == "Returned" else f"{Theme.WARNING}Active{Theme.RESET}"
                        data.append([t['id'], t['title'], t.get('date_due',''), st])
                Theme.table(["ID", "Book Title", "Due Date", "Status"], data)
                input("\nPress Enter...")
            elif ch == "0": break

    def render_catalog(self):
        Theme.header("Library Catalog")
        data = []
        for b in self.sys.db.data['buku']:
            data.append([b.isbn, b.judul, b.penulis, str(b.stok), b.status_display])
        Theme.table(["ISBN", "Title", "Author", "Qty", "Status"], data)
        input("\nPress Enter...")

if __name__ == "__main__":
    try:
        App().run()
    except KeyboardInterrupt:
        print("\nBye.")