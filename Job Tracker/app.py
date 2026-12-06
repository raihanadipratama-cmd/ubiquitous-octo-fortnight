import sqlite3
from flask import Flask, render_template, request, redirect, url_for

app = Flask(__name__)
DB_NAME = "tracker.db"

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_name TEXT NOT NULL,
            position TEXT NOT NULL,
            job_url TEXT,
            status TEXT NOT NULL,
            applied_date TEXT NOT NULL,
            notes TEXT
        )
    ''')
    conn.commit()
    conn.close()

@app.route('/')
def index():
    search_query = request.args.get('q', '').strip()
    status_filter = request.args.get('status', 'All')

    conn = get_db_connection()
    
    # Ambil semua data dulu untuk menghitung angka kartu statistik di atas
    all_apps = conn.execute('SELECT * FROM applications').fetchall()
    total = len(all_apps)
    interview = sum(1 for a in all_apps if a['status'] in ['Interview', 'Test'])
    offer = sum(1 for a in all_apps if a['status'] == 'Offer')

    # Susun query pencarian & filter dinamis (aman dengan parameter '?')
    query = 'SELECT * FROM applications WHERE 1=1'
    params = []

    if search_query:
        query += ' AND (company_name LIKE ? OR position LIKE ?)'
        params.extend([f'%{search_query}%', f'%{search_query}%'])

    if status_filter and status_filter != 'All':
        query += ' AND status = ?'
        params.append(status_filter)

    query += ' ORDER BY applied_date DESC'
    apps = conn.execute(query, params).fetchall()
    conn.close()

    return render_template(
        'index.html',
        apps=apps,
        total=total,
        interview=interview,
        offer=offer,
        search_query=search_query,
        status_filter=status_filter
    )

@app.route('/add', methods=['POST'])
def add_application():
    company_name = request.form['company_name']
    position = request.form['position']
    job_url = request.form['job_url']
    status = request.form['status']
    applied_date = request.form['applied_date']
    notes = request.form['notes']

    conn = get_db_connection()
    conn.execute('''
        INSERT INTO applications (company_name, position, job_url, status, applied_date, notes)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (company_name, position, job_url, status, applied_date, notes))
    conn.commit()
    conn.close()
    return redirect(url_for('index'))

@app.route('/update/<int:id>', methods=['POST'])
def update_status(id):
    new_status = request.form['status']
    conn = get_db_connection()
    conn.execute('UPDATE applications SET status = ? WHERE id = ?', (new_status, id))
    conn.commit()
    conn.close()
    return redirect(url_for('index'))

@app.route('/delete/<int:id>', methods=['POST'])
def delete_application(id):
    conn = get_db_connection()
    conn.execute('DELETE FROM applications WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('index'))

if __name__ == '__main__':
    init_db()
    app.run(debug=True)
