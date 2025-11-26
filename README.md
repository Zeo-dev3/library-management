# 📚 Sistem Manajemen Perpustakaan (CLI)

> **Tugas Praktikum Pemrograman Python / PBO**
>
> Aplikasi berbasis _Command Line Interface_ (CLI) untuk mengelola peminjaman buku perpustakaan, manajemen stok, dan keanggotaan.

![Python](https://img.shields.io/badge/Python-3.8%2B-blue) ![License](https://img.shields.io/badge/License-MIT-green) ![Status](https://img.shields.io/badge/Status-Completed-success)

## 📋 Deskripsi Project

Aplikasi ini dibuat untuk memenuhi tugas besar praktikum pemrograman. Sistem ini mensimulasikan operasional perpustakaan sederhana di mana terdapat dua jenis pengguna:

1. **Pustakawan (Admin):** Mengelola inventaris buku dan memantau transaksi.
2. **Anggota (User):** Melakukan peminjaman dan pengembalian buku secara mandiri.

Aplikasi ini menerapkan konsep **CRUD** (Create, Read, Update, Delete) sederhana, **OOP** (Object-Oriented Programming), dan penyimpanan data menggunakan **JSON**.

## Fitur Utama

### 🗝️ Keamanan & Autentikasi

- **Login & Register:** Sistem pemisahan akun antara Pustakawan dan Anggota.
- **Password Hashing:** Password disimpan menggunakan enkripsi SHA-256 (tidak _plain text_) untuk keamanan.

### 🧏 Fitur Pustakawan (Admin)

- Menambah stok buku baru (Input ISBN, Judul, Penulis, Stok).
- Melihat katalog buku lengkap beserta sisa stok.
- Melihat riwayat transaksi seluruh anggota (Log Peminjaman).

### 🧏‍♀️ Fitur Anggota (User)

- Melihat katalog buku yang tersedia.
- **Validasi Peminjaman:** Tidak bisa meminjam jika stok habis atau sedang meminjam buku yang sama.
- **Sistem Denda:** Otomatis menghitung denda (Rp 5.000/hari) jika pengembalian melewati batas waktu (default 7 hari).
- Melihat status pinjaman aktif saya.
