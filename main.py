import json
import os
import time
import sys
import hashlib
from datetime import datetime, timedelta

# --- KONFIGURASI ---
DB_FILE = "perpus_final_v2.json"
DENDA_PER_HARI = 5000
DURASI_PINJAM_DEFAULT = 7

# --- UTILS ---
class Color:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    GREEN = '\033[92m'
    FAIL = '\033[91m'
    END = '\033[0m'

def clear_screen():
    os.system('cls' if os.name == 'nt' else 'clear')

def hash_pass(password):
    return hashlib.sha256(password.encode()).hexdigest()

def format_rupiah(angka):
    return f"Rp {angka:,}".replace(",", ".")

# --- DATABASE ---
class Database:
    def __init__(self):
        self.data = {"users": [], "buku": [], "transaksi": []}
        self.load_data()

    def load_data(self):
        if os.path.exists(DB_FILE):
            try:
                with open(DB_FILE, 'r') as f:
                    self.data = json.load(f)
            except: self.save_data()
        else: self.save_data()

    def save_data(self):
        with open(DB_FILE, 'w') as f:
            json.dump(self.data, f, indent=4)

# --- SISTEM PERPUSTAKAAN ---
class Perpustakaan:
    def __init__(self):
        self.db = Database()
        self.active_user = None

    def register(self, username, password, nama, role):
        if any(u['username'] == username for u in self.db.data['users']):
            return False, "Username sudah dipakai!"
        
        prefix = "ADM" if role == "Pustakawan" else "M"
        new_id = f"{prefix}{len(self.db.data['users'])+1:03d}"
        
        self.db.data['users'].append({
            "id": new_id,
            "username": username,
            "password": hash_pass(password),
            "nama": nama,
            "role": role
        })
        self.db.save_data()
        return True, f"Registrasi Berhasil! ID: {new_id}"

    def login(self, username, password):
        hashed = hash_pass(password)
        for user in self.db.data['users']:
            if user['username'] == username and user['password'] == hashed:
                self.active_user = user
                return True, f"Login Berhasil: {user['nama']}"
        return False, "Username/Password salah."

    # --- FITUR PUSTAKAWAN (EDIT) ---
    def tambah_buku(self, isbn, judul, penulis, stok):
        # Validasi input buku
        if not judul.strip() or not isbn.strip():
            return "Data buku tidak boleh kosong!"

        for b in self.db.data['buku']:
            if b['isbn'] == isbn:
                b['stok'] += stok
                self.db.save_data()
                return "Stok berhasil ditambahkan."
        
        self.db.data['buku'].append({
            "isbn": isbn, "judul": judul, "penulis": penulis,
            "stok": stok, "dipinjam": 0
        })
        self.db.save_data()
        return "Buku baru berhasil ditambahkan."

    # --- FITUR ANGGOTA (TRANSAKSI) ---
    def pinjam_buku(self, keyword):
        # [FIX] Validasi Input Kosong agar tidak asal ambil buku pertama
        if not keyword or not keyword.strip():
            return False, "Input pencarian tidak boleh kosong!"

        if not self.active_user: return False, "Login diperlukan."

        # Cari buku (Logic pencarian diperbaiki)
        keyword = keyword.lower().strip()
        target_buku = None
        
        for b in self.db.data["buku"]:
            # Cek ISBN persis ATAU Judul mengandung kata kunci
            if keyword == b["isbn"].lower() or keyword in b["judul"].lower():
                target_buku = b
                break
        
        if not target_buku: return False, "Buku tidak ditemukan."
        if target_buku['stok'] <= 0: return False, "Stok buku habis."

        # Cek duplikasi peminjaman
        cek_pinjam = [t for t in self.db.data['transaksi'] 
                      if t['id_user'] == self.active_user['id'] 
                      and t['isbn'] == target_buku['isbn'] 
                      and t['status'] == "Dipinjam"]
        if cek_pinjam: return False, "Anda sedang meminjam buku ini."

        # Proses Pinjam
        tgl_pinjam = datetime.now()
        tgl_kembali = tgl_pinjam + timedelta(days=DURASI_PINJAM_DEFAULT)
        
        trx = {
            "id_trx": f"T{int(time.time())}",
            "id_user": self.active_user['id'],
            "nama_peminjam": self.active_user['nama'],
            "judul_buku": target_buku['judul'],
            "isbn": target_buku['isbn'],
            "tgl_pinjam": tgl_pinjam.strftime("%Y-%m-%d"),
            "batas_kembali": tgl_kembali.strftime("%Y-%m-%d"),
            "status": "Dipinjam"
        }
        
        target_buku['stok'] -= 1
        target_buku['dipinjam'] += 1
        self.db.data['transaksi'].append(trx)
        self.db.save_data()
        return True, f"Berhasil meminjam '{target_buku['judul']}'"

    def kembalikan_buku(self, id_trx):
        if not id_trx or not id_trx.strip():
            return False, "ID Transaksi tidak boleh kosong."

        trx = next((t for t in self.db.data['transaksi'] if t['id_trx'] == id_trx), None)
        if not trx: return False, "ID Transaksi tidak ditemukan."
        if trx['status'] == "Selesai": return False, "Sudah dikembalikan sebelumnya."
        
        if self.active_user['role'] == "Anggota" and trx['id_user'] != self.active_user['id']:
             return False, "Akses ditolak. Ini bukan peminjaman Anda."

        # Hitung Denda
        telat = (datetime.now() - datetime.strptime(trx['batas_kembali'], "%Y-%m-%d")).days
        denda = telat * DENDA_PER_HARI if telat > 0 else 0

        trx.update({"status": "Selesai", "tgl_kembali": datetime.now().strftime("%Y-%m-%d"), "denda": denda})

        # Kembalikan Stok
        buku = next((b for b in self.db.data['buku'] if b['isbn'] == trx['isbn']), None)
        if buku:
            buku['stok'] += 1
            buku['dipinjam'] -= 1
        
        self.db.save_data()
        return True, f"Pengembalian Sukses. Denda: {format_rupiah(denda)}"

# --- CLI ---
class AppCLI:
    def __init__(self):
        self.app = Perpustakaan()

    def run(self):
        while True:
            clear_screen()
            print(f"{Color.HEADER}=== SISTEM PERPUSTAKAAN v2.0 ==={Color.END}")
            print("1. Login")
            print("2. Register")
            print("0. Keluar")
            p = input(">> ")
            if p == "1": self.menu_login()
            elif p == "2": self.menu_register()
            elif p == "0": break

    def menu_register(self):
        clear_screen()
        print("--- REGISTER ---")
        u = input("Username : ")
        p = input("Password : ")
        n = input("Nama     : ")
        print("Role: [1] Pustakawan  [2] Anggota")
        r = "Pustakawan" if input(">> ") == "1" else "Anggota"
        
        sukses, msg = self.app.register(u, p, n, r)
        print(msg); input()

    def menu_login(self):
        clear_screen()
        print("--- LOGIN ---")
        u = input("Username : ")
        p = input("Password : ")
        sukses, msg = self.app.login(u, p)
        print(msg); time.sleep(1)
        
        if sukses:
            if self.app.active_user['role'] == "Pustakawan": self.dash_admin()
            else: self.dash_user()

    # --- DASHBOARD ADMIN ---
    def dash_admin(self):
        while True:
            clear_screen()
            print(f"{Color.HEADER}[ADMIN] {self.app.active_user['nama']}{Color.END}")
            print("1. Tambah Buku / Stok")
            print("2. Lihat Katalog")
            print("3. Riwayat Transaksi")
            print("0. Logout")
            p = input(">> ")
            
            if p == "1":
                i = input("ISBN    : ")
                j = input("Judul   : ")
                pn = input("Penulis : ")
                try:
                    s = int(input("Stok    : "))
                    print(self.app.tambah_buku(i, j, pn, s))
                except: print("Stok harus angka.")
                input("Enter...")
            elif p == "2": self.tampil_katalog()
            elif p == "3":
                print("\n--- SEMUA TRANSAKSI ---")
                for t in self.app.db.data['transaksi']:
                    print(f"[{t['id_trx']}] {t['nama_peminjam']} - {t['judul_buku']} ({t['status']})")
                input("Enter...")
            elif p == "0": break

    # --- DASHBOARD USER ---
    def dash_user(self):
        while True:
            clear_screen()
            print(f"{Color.HEADER}[ANGGOTA] {self.app.active_user['nama']}{Color.END}")
            print("1. Lihat Katalog Buku")  # Menu khusus lihat buku
            print("2. Pinjam Buku")
            print("3. Kembalikan Buku")
            print("4. Status Pinjaman Saya")
            print("0. Logout")
            p = input(">> ")

            if p == "1":
                self.tampil_katalog() # Hanya menampilkan, tidak ada opsi edit
            
            elif p == "2":
                print("\n--- PINJAM BUKU ---")
                # Tampilkan list singkat biar user tau mau ngetik apa
                for b in self.app.db.data['buku']:
                    if b['stok'] > 0: print(f"- {b['judul']}")
                
                print("\n(Ketik judul buku atau ISBN)")
                k = input("Cari Buku: ")
                sukses, msg = self.app.pinjam_buku(k)
                print(f"{Color.GREEN if sukses else Color.FAIL}{msg}{Color.END}")
                input("Enter...")

            elif p == "3":
                id_t = input("Masukkan ID Transaksi (lihat di menu 4): ")
                sukses, msg = self.app.kembalikan_buku(id_t)
                print(msg); input("Enter...")

            elif p == "4":
                print("\n--- PINJAMAN SAYA ---")
                saya = self.app.active_user['id']
                for t in self.app.db.data['transaksi']:
                    if t['id_user'] == saya:
                        print(f"[{t['id_trx']}] {t['judul_buku']} | Batas: {t['batas_kembali']} | Status: {t['status']}")
                input("Enter...")

            elif p == "0": break

    def tampil_katalog(self):
        print("\n--- KATALOG PERPUSTAKAAN ---")
        if not self.app.db.data['buku']:
            print("Belum ada buku.")
        else:
            print(f"{'ISBN':<10} | {'JUDUL':<30} | {'PENULIS':<20} | {'STOK'}")
            print("-" * 70)
            for b in self.app.db.data['buku']:
                print(f"{b['isbn']:<10} | {b['judul'][:30]:<30} | {b['penulis'][:20]:<20} | {b['stok']}")
        input("\nTekan Enter kembali...")

if __name__ == "__main__":
    AppCLI().run()