#!/usr/bin/env python3
"""Hanni's Blog - A personal blog for sharing thoughts"""

import os
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'hanni-secret-key-change-in-production'
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

DB_PATH = os.path.join(os.path.dirname(__file__), 'blog.db')

def init_db():
    """Initialize the database"""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            image_filename TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/')
def index():
    """List all posts"""
    conn = get_db_connection()
    posts = conn.execute('SELECT * FROM posts ORDER BY created_at DESC').fetchall()
    conn.close()
    return render_template('index.html', posts=posts)

@app.route('/post/<int:post_id>')
def post(post_id):
    """View a single post"""
    conn = get_db_connection()
    post = conn.execute('SELECT * FROM posts WHERE id = ?', (post_id,)).fetchone()
    conn.close()
    if post is None:
        return "Post not found", 404
    return render_template('post.html', post=post)

@app.route('/new', methods=('GET', 'POST'))
def new_post():
    """Create a new post"""
    if request.method == 'POST':
        title = request.form['title']
        content = request.form['content']
        image = request.files.get('image')
        
        image_filename = None
        if image and allowed_file(image.filename):
            filename = secure_filename(image.filename)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_')
            image_filename = timestamp + filename
            image.save(os.path.join(app.config['UPLOAD_FOLDER'], image_filename))
        
        if title and content:
            conn = get_db_connection()
            conn.execute(
                'INSERT INTO posts (title, content, image_filename) VALUES (?, ?, ?)',
                (title, content, image_filename)
            )
            conn.commit()
            conn.close()
            return redirect(url_for('index'))
    
    return render_template('new.html')

@app.route('/edit/<int:post_id>', methods=('GET', 'POST'))
def edit_post(post_id):
    """Edit an existing post"""
    conn = get_db_connection()
    post = conn.execute('SELECT * FROM posts WHERE id = ?', (post_id,)).fetchone()
    
    if request.method == 'POST':
        title = request.form['title']
        content = request.form['content']
        image = request.files.get('image')
        
        image_filename = post['image_filename']
        if image and allowed_file(image.filename):
            filename = secure_filename(image.filename)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_')
            image_filename = timestamp + filename
            image.save(os.path.join(app.config['UPLOAD_FOLDER'], image_filename))
        
        conn.execute(
            'UPDATE posts SET title = ?, content = ?, image_filename = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
            (title, content, image_filename, post_id)
        )
        conn.commit()
        conn.close()
        return redirect(url_for('post', post_id=post_id))
    
    conn.close()
    return render_template('edit.html', post=post)

@app.route('/delete/<int:post_id>', methods=('POST',))
def delete_post(post_id):
    """Delete a post"""
    conn = get_db_connection()
    conn.execute('DELETE FROM posts WHERE id = ?', (post_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('index'))

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# API for external access
@app.route('/api/posts', methods=['GET'])
def api_posts():
    """API to get all posts"""
    conn = get_db_connection()
    posts = conn.execute('SELECT id, title, created_at FROM posts ORDER BY created_at DESC').fetchall()
    conn.close()
    return {'posts': [dict(row) for row in posts]}

@app.route('/api/post/<int:post_id>', methods=['GET'])
def api_post(post_id):
    """API to get a single post"""
    conn = get_db_connection()
    post = conn.execute('SELECT * FROM posts WHERE id = ?', (post_id,)).fetchone()
    conn.close()
    if post is None:
        return {'error': 'Post not found'}, 404
    return dict(post)

# ============================================================================
# DOWNLOAD TOOL
# ============================================================================
import subprocess
import threading
import json
import os

DOWNLOADS_DIR = "/mnt/c/Users/alexlocal/Videos"
os.makedirs(DOWNLOADS_DIR, exist_ok=True)

# In-memory job queue
download_jobs = {}
job_counter = 0

def run_download(job_id, url, format_type, quality):
    """Run yt-dlp in a thread"""
    try:
        if format_type == "audio":
            output_template = os.path.join(DOWNLOADS_DIR, "%(title)s.%(ext)s")
            cmd = [
                "yt-dlp",
                "-x", "--audio-format", "mp3", "--audio-quality", "0",
                "-o", output_template, url
            ]
        elif format_type == "video_audio":
            output_template = os.path.join(DOWNLOADS_DIR, "%(title)s.%(ext)s")
            cmd = ["yt-dlp", "-f", "best[ext=mp4]/best", "-o", output_template, url]
        else:  # video
            output_template = os.path.join(DOWNLOADS_DIR, "%(title)s.%(ext)s")
            cmd = ["yt-dlp", "-f", "best[ext=mp4]/best", "-o", output_template, url]

        download_jobs[job_id]["status"] = "running"
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        
        if result.returncode == 0:
            # Extract filename from output
            for line in result.stdout.split("\n"):
                if "[download]" in line and "Destination:" in line:
                    filename = line.split("Destination:")[1].strip()
                    download_jobs[job_id]["filename"] = os.path.basename(filename)
                    break
            download_jobs[job_id]["status"] = "done"
            download_jobs[job_id]["output"] = result.stdout
        else:
            download_jobs[job_id]["status"] = "error"
            download_jobs[job_id]["error"] = result.stderr[:500]
    except Exception as e:
        download_jobs[job_id]["status"] = "error"
        download_jobs[job_id]["error"] = str(e)

@app.route('/downloads')
def downloads_page():
    """Download tool page"""
    return render_template('downloads.html')

@app.route('/api/download', methods=['POST'])
def api_download():
    """Start a download job"""
    global job_counter
    data = request.get_json()
    url = data.get('url', '').strip()
    format_type = data.get('format', 'video')  # video, audio, video_audio
    quality = data.get('quality', 'best')
    
    if not url:
        return {'error': 'URL required'}, 400
    
    job_counter += 1
    job_id = job_counter
    download_jobs[job_id] = {
        'url': url,
        'format': format_type,
        'quality': quality,
        'status': 'queued',
        'filename': None,
        'output': None,
        'error': None
    }
    
    thread = threading.Thread(target=run_download, args=(job_id, url, format_type, quality))
    thread.daemon = True
    thread.start()
    
    return {'job_id': job_id, 'status': 'queued'}

@app.route('/api/jobs')
def api_jobs():
    """Get all jobs status"""
    return json.dumps(download_jobs)

@app.route('/api/job/<int:job_id>')
def api_job(job_id):
    """Get single job status"""
    if job_id not in download_jobs:
        return {'error': 'Job not found'}, 404
    return json.dumps(download_jobs[job_id])

# ============================================================================
# MAIN
# ============================================================================
if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=True)
