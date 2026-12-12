import os
import csv
import io
import sqlite3
from datetime import date, datetime
from functools import wraps
import pandas as pd
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file, Response
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'rahasia_gudang_super_aman'

# Daftar akun login
USERS = {
    "admin": {
        "password": generate_password_hash("admin123"),
        "role": "Admin Gudang"
    },
    "staf": {
        "password": generate_password_hash("staf123"),
        "role": "Staf Operasional"
    }
}

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            flash("Silakan login terlebih dahulu.", "warning")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            return redirect(url_for('login'))
        if session.get('role') != 'admin':
            flash("Akses ditolak! Halaman ini hanya untuk Manager / Admin.", "danger")
            return redirect('/transactions')
        return f(*args, **kwargs)
    return decorated_function

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'username' in session:
        return redirect('/' if session.get('role') == 'admin' else '/transactions')

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        user = USERS.get(username)
        if user and check_password_hash(user['password'], password):
            session['username'] = username
            session['role'] = 'admin' if username == 'admin' else 'staff'
            
            # Arahkan otomatis sesuai jabatan
            if session['role'] == 'admin':
                return redirect('/')
            else:
                return redirect('/transactions')
        else:
            flash("Username atau password salah!", "danger")

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash("Anda telah keluar dari sistem.", "info")
    return redirect(url_for('login'))

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_NAME = os.path.join(BASE_DIR, 'warehouse.db')

def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kode_barang TEXT UNIQUE NOT NULL,
            nama_barang TEXT NOT NULL,
            kategori TEXT NOT NULL,
            satuan TEXT NOT NULL,
            stok_minimum INTEGER DEFAULT 5,
            stok INTEGER DEFAULT 0
        )
    ''')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tanggal TEXT NOT NULL,
            jenis TEXT NOT NULL,
            item_id INTEGER NOT NULL,
            jumlah INTEGER NOT NULL,
            pihak_terkait TEXT,
            keterangan TEXT,
            FOREIGN KEY (item_id) REFERENCES items (id)
        )
    ''')
    conn.commit()
    conn.close()

@app.route('/')
@admin_required
def dashboard():
    conn = get_db()
    today = date.today().isoformat()
    
    total_items = conn.execute('SELECT COUNT(*) FROM items').fetchone()[0]
    total_stock = conn.execute('SELECT COALESCE(SUM(stok), 0) FROM items').fetchone()[0]
    in_today = conn.execute("SELECT COALESCE(SUM(jumlah), 0) FROM transactions WHERE jenis='MASUK' AND tanggal=?", (today,)).fetchone()[0]
    out_today = conn.execute("SELECT COALESCE(SUM(jumlah), 0) FROM transactions WHERE jenis='KELUAR' AND tanggal=?", (today,)).fetchone()[0]
    
    low_stock_items = conn.execute('SELECT * FROM items WHERE stok <= stok_minimum ORDER BY stok ASC').fetchall()
    recent_tx = conn.execute('''
        SELECT t.*, i.kode_barang, i.nama_barang, i.kategori, i.satuan
        FROM transactions t
        JOIN items i ON t.item_id = i.id
        ORDER BY t.tanggal DESC, t.id DESC LIMIT 10
    ''').fetchall()

      # 1. Data Barang Teramai Dibeli Customer (Top 5 Barang Keluar Terbanyak)
    top_items = conn.execute('''
        SELECT i.kode_barang, i.nama_barang, i.kategori, i.satuan, COALESCE(SUM(t.jumlah), 0) AS total_keluar
        FROM transactions t
        JOIN items i ON t.item_id = i.id
        WHERE t.jenis = 'KELUAR'
        GROUP BY i.id
        ORDER BY total_keluar DESC
        LIMIT 5
    ''').fetchall()

      # 2. Data Grafik Tren Barang Keluar 7 Tanggal Transaksi Terakhir
    chart_rows = conn.execute('''
        SELECT tanggal, SUM(jumlah) AS total
        FROM transactions
        WHERE jenis = 'KELUAR'
        GROUP BY tanggal
        ORDER BY tanggal DESC
        LIMIT 7
    ''').fetchall()
    chart_rows = list(reversed(chart_rows))
    chart_labels = [r['tanggal'] for r in chart_rows]
    chart_values = [r['total'] for r in chart_rows]
    
    conn.close()
    return render_template('dashboard.html', 
                           total_items=total_items, total_stock=total_stock,
                           in_today=in_today, out_today=out_today,
                           low_stock_items=low_stock_items, recent_tx=recent_tx,
                           top_items=top_items, chart_labels=chart_labels, chart_values=chart_values)

@app.route('/items', methods=['GET', 'POST'])
@login_required
def items():
    conn = get_db()
    if request.method == 'POST':
        kode_barang = request.form.get('kode_barang', '').strip().upper()
        nama_barang = request.form.get('nama_barang', '').strip()
        kategori = request.form.get('kategori', '').strip()
        satuan = request.form.get('satuan', '').strip()
        stok_minimum = int(request.form.get('stok_minimum', 0))
        stok_awal = int(request.form.get('stok', 0))

        try:
            conn.execute('''
                INSERT INTO items (kode_barang, nama_barang, kategori, satuan, stok_minimum, stok)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (kode_barang, nama_barang, kategori, satuan, stok_minimum, stok_awal))
            conn.commit()
            flash(f"Barang '{nama_barang}' berhasil ditambahkan!", "success")
        except sqlite3.IntegrityError:
            flash(f"Kode Barang '{kode_barang}' sudah ada!", "danger")
        conn.close()
        return redirect('/items')

    q = request.args.get('q', '').strip()
    if q:
        all_items = conn.execute(
            'SELECT * FROM items WHERE kode_barang LIKE ? OR nama_barang LIKE ? OR kategori LIKE ? ORDER BY nama_barang ASC',
            (f'%{q}%', f'%{q}%', f'%{q}%')
        ).fetchall()
    else:
        all_items = conn.execute('SELECT * FROM items ORDER BY nama_barang ASC').fetchall()
    conn.close()
    return render_template('items.html', items=all_items, q=q)

# FITUR EDIT MASTER BARANG
@app.route('/items/edit/<int:item_id>', methods=['POST'])
@login_required
@admin_required
def edit_item(item_id):
    kode_barang = request.form.get('kode_barang', '').strip().upper()
    nama_barang = request.form.get('nama_barang', '').strip()
    kategori = request.form.get('kategori', '').strip()
    satuan = request.form.get('satuan', '').strip()
    stok_minimum = int(request.form.get('stok_minimum', 0))

    conn = get_db()
    try:
        conn.execute('''
            UPDATE items 
            SET kode_barang = ?, nama_barang = ?, kategori = ?, satuan = ?, stok_minimum = ?
            WHERE id = ?
        ''', (kode_barang, nama_barang, kategori, satuan, stok_minimum, item_id))
        conn.commit()
        flash(f"Data barang '{nama_barang}' berhasil diperbarui.", "success")
    except sqlite3.IntegrityError:
        flash(f"Gagal update: Kode Barang '{kode_barang}' sudah digunakan barang lain!", "danger")
    finally:
        conn.close()

    return redirect('/items')

# FITUR HAPUS MASTER BARANG
@app.route('/items/delete/<int:item_id>', methods=['POST'])
@login_required
@admin_required
def delete_item(item_id):
    conn = get_db()
    cek_transaksi = conn.execute('SELECT COUNT(*) FROM transactions WHERE item_id = ?', (item_id,)).fetchone()[0]
    
    if cek_transaksi > 0:
        conn.close()
        flash("Barang tidak bisa dihapus karena sudah memiliki riwayat transaksi keluar/masuk!", "warning")
        return redirect('/items')

    conn.execute('DELETE FROM items WHERE id = ?', (item_id,))
    conn.commit()
    conn.close()
    flash("Master barang berhasil dihapus.", "info")
    return redirect('/items')

@app.route('/transactions', methods=['GET', 'POST'])
@login_required
def transactions():
    conn = get_db()
    if request.method == 'POST':
        tanggal = request.form['tanggal']
        jenis = request.form['jenis']
        item_id = int(request.form['item_id'])
        jumlah = int(request.form['jumlah'])
        pihak = request.form.get('pihak_terkait', '').strip()
        keterangan = request.form.get('keterangan', '').strip()

        item = conn.execute('SELECT * FROM items WHERE id = ?', (item_id,)).fetchone()
        if not item or jumlah <= 0:
            flash('Data barang atau jumlah tidak valid.', 'danger')
            conn.close()
            return redirect(url_for('transactions'))

        if jenis == 'KELUAR' and item['stok'] < jumlah:
            flash(f"Stok tidak mencukupi! Sisa stok {item['nama_barang']} hanya {item['stok']} {item['satuan']}.", 'danger')
            conn.close()
            return redirect(url_for('transactions'))

        new_stok = item['stok'] + jumlah if jenis == 'MASUK' else item['stok'] - jumlah
        conn.execute('UPDATE items SET stok = ? WHERE id = ?', (new_stok, item_id))
        conn.execute(
            'INSERT INTO transactions (tanggal, jenis, item_id, jumlah, pihak_terkait, keterangan) VALUES (?, ?, ?, ?, ?, ?)',
            (tanggal, jenis, item_id, jumlah, pihak, keterangan)
        )
        conn.commit()
        conn.close()
        flash(f'Transaksi barang {jenis} berhasil dicatat!', 'success')
        return redirect(url_for('transactions'))

    all_items = conn.execute('SELECT * FROM items ORDER BY nama_barang ASC').fetchall()
    tx_list = conn.execute('''
        SELECT t.*, i.kode_barang, i.nama_barang, i.kategori, i.satuan
        FROM transactions t
        JOIN items i ON t.item_id = i.id
        ORDER BY t.tanggal DESC, t.id DESC
    ''').fetchall()
    conn.close()
    return render_template('transactions.html', items=all_items, transactions=tx_list, today=date.today().isoformat())

init_db()

if __name__ == '__main__':
    app.run(debug=True, port=5050)
