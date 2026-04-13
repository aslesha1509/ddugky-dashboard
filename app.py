from flask import Flask, render_template, request, redirect, session , url_for , jsonify
from flask_mysqldb import MySQL
import pandas as pd

app = Flask(__name__)
app.secret_key = 'secretkey'

# MySQL config
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = '1234567890'
app.config['MYSQL_DB'] = 'kaushal_dashboard'

mysql = MySQL(app)

@app.route("/")
def home():
    return "Hello World"

# ==========================
# 🔐 LOGIN
# ==========================
@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM users WHERE username=%s AND password=%s", (username, password))
        user = cur.fetchone()

        if user:
            session['loggedin'] = True
            return redirect('/dashboard')
        else:
            return "Invalid credentials"

    return render_template('login.html')



# DASHBOARD

@app.route('/dashboard', methods=['GET', 'POST'])
def dashboard():
    cur = mysql.connection.cursor()

    # 🔹 Load PIA list
    cur.execute("SELECT id, pia_name FROM pia")
    pia_list = cur.fetchall()

    selected_pia = None
    pia_details = None
    batches = []
    selected_batch = None
    candidates = []

    # 🔹 Stats
    total = 0
    freezed = 0
    active = 0

    # 🔹 Chart Data
    sc = st = others = 0
    women = pwd = 0

    # Notification
    warning = 0

    pia_id = request.form.get('pia_id')
    batch_id = request.form.get('batch_id')

    if not pia_id and not batch_id:

        cur.execute("""
            SELECT 
                COUNT(*) AS total,
                SUM(CASE WHEN enrollment_date IS NOT NULL AND DATEDIFF(CURDATE(), enrollment_date) >= 10 THEN 1 ELSE 0 END) AS freezed,
                SUM(CASE WHEN enrollment_date IS NOT NULL AND DATEDIFF(CURDATE(), enrollment_date) < 10 THEN 1 ELSE 0 END) AS active
            FROM candidates
        """)
        result = cur.fetchone()

        total = result[0] or 0
        freezed = result[1] or 0
        active = result[2] or 0

        # Category
        cur.execute("""
            SELECT category, COUNT(*) 
            FROM candidates 
            GROUP BY category
        """)
        cat_data = dict(cur.fetchall())

        sc = cat_data.get('SC', 0)
        st = cat_data.get('ST', 0)
        others = cat_data.get('OBC', 0) + cat_data.get('General', 0)

        # Women
        cur.execute("SELECT COUNT(*) FROM candidates WHERE gender='F'")
        women = cur.fetchone()[0] or 0

        # PWD
        cur.execute("SELECT COUNT(*) FROM candidates WHERE pwd_status IN ('Yes','Y')")
        pwd = cur.fetchone()[0] or 0

    # 🔹 WHEN BATCH SELECTED
    elif batch_id:
        selected_batch = int(batch_id)
        selected_pia = int(pia_id) if pia_id else None

        # PIA details
        if pia_id:
            cur.execute("SELECT * FROM pia WHERE id=%s", (pia_id,))
            pia_details = cur.fetchone()

            cur.execute("SELECT * FROM batch WHERE pia_id=%s", (pia_id,))
            batches = cur.fetchall()

        # Candidates
        cur.execute("""
            SELECT 
                id, name, gender, category, pwd_status, state, enrollment_date,
                DATEDIFF(CURDATE(), enrollment_date) AS days_passed,
                CASE 
                    WHEN DATEDIFF(CURDATE(), enrollment_date) >= 10 THEN 'Freezed'
                    ELSE 'Active'
                END AS status
            FROM candidates
            WHERE batch_id=%s
        """, (batch_id,))
        candidates = cur.fetchall()

        # Stats
        cur.execute("""
            SELECT 
                COUNT(*),
                SUM(CASE WHEN DATEDIFF(CURDATE(), enrollment_date) >= 10 THEN 1 ELSE 0 END),
                SUM(CASE WHEN DATEDIFF(CURDATE(), enrollment_date) < 10 THEN 1 ELSE 0 END)
            FROM candidates
            WHERE batch_id=%s
        """, (batch_id,))
        result = cur.fetchone()

        total = result[0] or 0
        freezed = result[1] or 0
        active = result[2] or 0

    # 🔹 WHEN PIA SELECTED
    elif pia_id:
        selected_pia = int(pia_id)

        # PIA details
        cur.execute("SELECT * FROM pia WHERE id=%s", (pia_id,))
        pia_details = cur.fetchone()

        # Batches
        cur.execute("SELECT * FROM batch WHERE pia_id=%s", (pia_id,))
        batches = cur.fetchall()

        # Stats
        cur.execute("""
            SELECT 
                COUNT(*),
                SUM(CASE WHEN DATEDIFF(CURDATE(), enrollment_date) >= 10 THEN 1 ELSE 0 END),
                SUM(CASE WHEN DATEDIFF(CURDATE(), enrollment_date) < 10 THEN 1 ELSE 0 END)
            FROM candidates c
            JOIN batch b ON c.batch_id = b.id
            WHERE b.pia_id=%s
        """, (pia_id,))
        result = cur.fetchone()

        total = result[0] or 0
        freezed = result[1] or 0
        active = result[2] or 0

    # ==========================
    # 🔔 GLOBAL NOTIFICATION (ALL CASES)
    # ==========================
    cur.execute("""
        SELECT COUNT(*)
        FROM candidates
        WHERE enrollment_date IS NOT NULL
        AND DATEDIFF(CURDATE(), enrollment_date) = 10
    """)
    warning = cur.fetchone()[0] or 0

    #  Get candidate names (day 9 warning)

    cur.execute("""
        SELECT name
        FROM candidates
        WHERE enrollment_date IS NOT NULL
        AND DATEDIFF(CURDATE(), enrollment_date) = 9
    """)

    warning_data = cur.fetchall()

    warning_list = [row[0] for row in warning_data]
    warning = len(warning_list)
    return render_template(
        'dashboard.html',
        pia_list=pia_list,
        selected_pia=selected_pia,
        pia_details=pia_details,
        batches=batches,
        selected_batch=selected_batch,
        candidates=candidates,
        total=total,
        freezed=freezed,
        active=active,
        sc=sc, st=st, others=others,
        women=women, pwd=pwd,
        warning=warning,
        warning_list = warning_list
    )

# ADD PIA
@app.route('/add_pia', methods=['GET', 'POST'])
def add_pia():
    if request.method == 'POST':
        pia_name = request.form['pia_name']
        project_name = request.form['project_name']
        state = request.form['state']
        centre_name = request.form['centre_name']
        centre_address = request.form['centre_address']

        cur = mysql.connection.cursor()
        cur.execute("""
            INSERT INTO pia 
            (pia_name, project_name, state, training_centre_name, training_centre_address)
            VALUES (%s, %s, %s, %s, %s)
        """, (pia_name, project_name, state, centre_name, centre_address))

        mysql.connection.commit()
        return redirect('/dashboard')

    return render_template('pia_form.html')

@app.route('/pia-details')
def pia_details():
    pia_id = request.args.get('pia_id')
    batch_id = request.args.get('batch_id')

    if not pia_id:
        return redirect('/dashboard')

    cur = mysql.connection.cursor()

    # 🔹 PIA details
    cur.execute("SELECT pia_name, project_name, state FROM pia WHERE id=%s", (pia_id,))
    pia_details = cur.fetchone()

    # 🔹 Batches under PIA
    cur.execute("""
        SELECT id, batch_number, state, registration_date, training_duration
        FROM batch
        WHERE pia_id=%s
    """, (pia_id,))
    batches = cur.fetchall()

    # 🔹 If batch clicked
    if batch_id:
        cur.execute("""
            SELECT id, name, category, gender, pwd_status
            FROM candidates
            WHERE batch_id=%s
        """, (batch_id,))
        candidates = cur.fetchall()
    else:
        # All candidates under PIA
        cur.execute("""
            SELECT c.id, c.name, c.category, c.gender, c.pwd_status
            FROM candidates c
            JOIN batch b ON c.batch_id = b.id
            WHERE b.pia_id=%s
        """, (pia_id,))
        candidates = cur.fetchall()

    return render_template(
        'pia_details.html',
        pia_details=pia_details,
        batches=batches,
        candidates=candidates
    )

#Add Batch 
@app.route('/add_batch', methods=['POST'])
def add_batch():
    pia_id = request.form['pia_id']
    batch_number = request.form['batch_number']
    state = request.form['state']
    registration_date = request.form['registration_date']
    training_duration = request.form['training_duration']

    cur = mysql.connection.cursor()
    cur.execute("""
        INSERT INTO batch (pia_id, batch_number, state, registration_date, training_duration)
        VALUES (%s, %s, %s, %s, %s)
    """, (pia_id, batch_number, state, registration_date, training_duration))

    mysql.connection.commit()

    return redirect(f"/pia-details?pia_id={pia_id}")

@app.route('/add-batch')
def add_batch_page():
    pia_id = request.args.get('pia_id')
    return render_template('add_batch.html', pia_id=pia_id)

@app.route('/save-batch', methods=['POST'])
def save_batch():
    pia_id = request.form['pia_id']
    batch_number = request.form['batch_number']
    state = request.form['state']
    registration_date = request.form['registration_date']
    training_duration = request.form['training_duration']

    cur = mysql.connection.cursor()
    cur.execute("""
        INSERT INTO batch (pia_id, batch_number, state, registration_date, training_duration)
        VALUES (%s, %s, %s, %s, %s)
    """, (pia_id, batch_number, state, registration_date, training_duration))

    mysql.connection.commit()

    return redirect(f"/pia-details?pia_id={pia_id}")

from MySQLdb.cursors import DictCursor


@app.route('/batch-details')
def batch_details():
    batch_id = request.args.get('batch_id')
    pia_id = request.args.get('pia_id')

    if not batch_id:
        return "Batch ID missing"

    cur = mysql.connection.cursor(DictCursor)

    # Batch details
    cur.execute("""
        SELECT id, batch_number, state, registration_date, training_duration
        FROM batch
        WHERE id=%s
    """, (batch_id,))
    batch = cur.fetchone()

    # ✅ ONLY ONE QUERY (KEEP THIS)
    cur.execute("""
        SELECT 
            id, name, gender, category, district,
            present_address, permanent_address,
            contact_details, alternate_contact, dob, pwd_status,

            DATEDIFF(CURDATE(), enrollment_date) AS days_passed,

            CASE 
                WHEN DATEDIFF(CURDATE(), enrollment_date) >= 10 THEN 'Freezed'
                ELSE 'Active'
            END AS status

        FROM candidates
        WHERE batch_id=%s
    """, (batch_id,))

    candidates = cur.fetchall()

    return render_template(
        'batch_details.html',
        batch=batch,
        candidates=candidates,
        batch_id=batch_id,
        pia_id=pia_id
    )

#Delete Batch
@app.route('/delete-batch')
def delete_batch():
    batch_id = request.args.get('batch_id')
    pia_id = request.args.get('pia_id')

    cur = mysql.connection.cursor()

    cur.execute("DELETE FROM candidates WHERE batch_id=%s", (batch_id,))

    cur.execute("DELETE FROM batch WHERE id=%s", (batch_id,))

    mysql.connection.commit()

    return redirect(url_for('pia_details', pia_id=pia_id))

#Edit Batch
@app.route('/edit-batch')
def edit_batch():
    batch_id = request.args.get('batch_id')

    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM batch WHERE id=%s", (batch_id,))
    batch = cur.fetchone()

    return render_template('edit_batch.html', batch=batch)

#Update Batch-Save
@app.route('/update-batch', methods=['POST'])
def update_batch():
    cur = mysql.connection.cursor()

    batch_id = request.form.get('batch_id')
    pia_id = request.form.get('pia_id')  

    batch_number = request.form.get('batch_number')
    state = request.form.get('state')
    registration_date = request.form.get('registration_date')
    training_duration = request.form.get('training_duration')

    cur.execute("""
        UPDATE batch
        SET batch_number=%s,
            state=%s,
            registration_date=%s,
            training_duration=%s
        WHERE id=%s
    """, (batch_number, state, registration_date, training_duration, batch_id))

    mysql.connection.commit()

    if not pia_id:
        cur.execute("SELECT pia_id FROM batch WHERE id=%s", (batch_id,))
        row = cur.fetchone()
        pia_id = row[0] if row else None

    return redirect(url_for('pia_details', pia_id=pia_id))

from MySQLdb.cursors import DictCursor

#Add Candidates
@app.route('/add-candidate', methods=['GET', 'POST'])
def add_candidate():
    if request.method == 'POST':

        batch_id = request.form.get('batch_id')
        print("Batch ID from form:", batch_id)  

        cur = mysql.connection.cursor(DictCursor)

        cur.execute("""
            INSERT INTO candidates (
                name, gender, identity_number, father_name, mother_name,
                category, district, present_address, permanent_address,
                contact_details, alternate_contact, dob, pwd_status,
                enrollment_date, batch_id
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CURDATE(), %s)
        """, (
            request.form.get('name'),
            request.form.get('gender'),
            request.form.get('identity_number'),
            request.form.get('father_name'),
            request.form.get('mother_name'),
            request.form.get('category'),
            request.form.get('district'),
            request.form.get('present_address'),
            request.form.get('permanent_address'),
            request.form.get('contact_details'),
            request.form.get('alternate_contact'),
            request.form.get('dob'),
            request.form.get('pwd_status'),
            batch_id
        ))

        mysql.connection.commit()

        return redirect(url_for('batch_details', batch_id=batch_id))

    batch_id = request.args.get('batch_id')
    return render_template('add_candidate.html', batch_id=batch_id)

#Edit Candidate
@app.route('/edit-candidate', methods=['GET', 'POST'])
def edit_candidate():
    candidate_id = request.args.get('id')
    cur = mysql.connection.cursor(DictCursor)
    if request.method == 'POST':
        name = request.form['name']
        gender = request.form['gender']
        category = request.form['category']
        district = request.form['district']
        present_address = request.form['present_address']
        permanent_address = request.form['permanent_address']
        contact = request.form['contact']
        alternate_contact = request.form['alternate_contact']
        dob = request.form['dob']
        pwd = request.form['pwd']

        
        cur.execute("""
            UPDATE candidates 
            SET name=%s, gender=%s, category=%s, district=%s,
                present_address=%s, permanent_address=%s,
                contact_details=%s, alternate_contact=%s,
                dob=%s, pwd_status=%s
            WHERE id=%s
        """, (name, gender, category, district, present_address,
              permanent_address, contact, alternate_contact,
              dob, pwd, candidate_id))

        cur.commit()

        return redirect(request.referrer)

    # GET request → fetch data
    
    cur.execute("SELECT * FROM candidates WHERE id=%s", (candidate_id,))
    candidate = cur.fetchone()

    return render_template('edit_candidate.html', c=candidate)

#Delete Candidate 
@app.route('/delete-candidate')
def delete_candidate():
    candidate_id = request.args.get('id')
    cur = mysql.connection.cursor()
   
    cur.execute("DELETE FROM candidates WHERE id=%s", (candidate_id,))
    mysql.connection.commit()

    return redirect(request.referrer)
#All Candidates
@app.route('/all-candidates')
def all_candidates():
    cur = mysql.connection.cursor()

    cur.execute("""
        SELECT 
            id,              -- 0
            name,            -- 1
            gender,          -- 2
            category,        -- 3
            district,        -- 4
            contact_details, -- 5
            enrollment_date, -- 6
            DATEDIFF(CURDATE(), enrollment_date) AS days_passed -- 7 ✅
        FROM candidates
    """)

    candidates = cur.fetchall()

    return render_template('all_candidates.html', candidates=candidates)

#Download candidate route
import csv
from flask import Response

@app.route('/download-candidates')
def download_candidates():
    cur = mysql.connection.cursor()

    cur.execute("""
        SELECT 
            id, name, gender, category, state, district,
            contact_details, enrollment_date
        FROM candidates
    """)

    data = cur.fetchall()

    def generate():
        yield 'ID,Name,Gender,Category,State,District,Contact,Enrollment Date\n'
        for row in data:
            yield ','.join(str(x) for x in row) + '\n'

    return Response(generate(), mimetype='text/csv',
                    headers={"Content-Disposition": "attachment;filename=candidates.csv"})

#Update Candidate
@app.route('/update-candidate', methods=['POST'])
def update_candidate():
    candidate_id = request.form.get('id')

    cur = mysql.connection.cursor()

    cur.execute("SELECT batch_id FROM candidates WHERE id=%s", (candidate_id,))
    result = cur.fetchone()
    batch_id = result[0]

    # form data
    name = request.form.get('name')
    gender = request.form.get('gender')
    category = request.form.get('category')
    district = request.form.get('district')
    present_address = request.form.get('present_address')
    permanent_address = request.form.get('permanent_address')
    contact = request.form.get('contact')
    alternate_contact = request.form.get('alternate_contact')
    dob = request.form.get('dob')
    pwd = request.form.get('pwd')

    # safety fallback
    if pwd not in ['Y', 'N']:
        pwd = 'N'

    # UPDATE
    cur.execute("""
        UPDATE candidates SET
            name=%s, gender=%s, category=%s, district=%s,
            present_address=%s, permanent_address=%s,
            contact_details=%s, alternate_contact=%s,
            dob=%s, pwd_status=%s
        WHERE id=%s
    """, (
        name, gender, category, district,
        present_address, permanent_address,
        contact, alternate_contact,
        dob, pwd, candidate_id
    ))

    mysql.connection.commit()
    cur.close()
    return redirect(url_for('batch_details', batch_id=batch_id))

@app.route('/view-candidates')
def view_candidates():
    batch_id = request.args.get('batch_id')

    cur = mysql.connection.cursor()

    if batch_id:
        #Candidates for specific batch
        cur.execute("""
            SELECT id, name, category, gender, pwd_status
            FROM candidates
            WHERE batch_id=%s
        """, (batch_id,))
    else:
        # 🔹 All candidates
        cur.execute("""
            SELECT id, name, category, gender, pwd_status
            FROM candidates
        """)

    candidates = cur.fetchall()

    return render_template('view_candidates.html', candidates=candidates)

# UPLOAD EXCEL
@app.route('/upload', methods=['GET', 'POST'])
def upload():
    if request.method == 'POST':
        file = request.files['file']
        df = pd.read_excel(file)

        cur = mysql.connection.cursor()

        for _, row in df.iterrows():
            cur.execute("""
                INSERT INTO candidates
                (name, gender, category, pwd_status, state, enrollment_date, batch_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (
                row['Name'],
                row['Gender'],
                row['Category'],
                row['PwD'],
                row['State'],
                row['Enrollment_Date'],
                row['Batch_ID']
            ))

        mysql.connection.commit()
        return redirect('/dashboard')

    return render_template('upload.html')

@app.route('/chat', methods=['POST'])
def chat():
    user_msg = request.json.get('message').lower()

    cur = mysql.connection.cursor()

    # 🔹 Search FAQ match
    cur.execute("SELECT question, answer FROM faqs")
    faqs = cur.fetchall()

    reply = "Sorry, I don't understand."

    for q, a in faqs:
        if q.lower() in user_msg:
            reply = a
            break

    # 🔹 If no FAQ match → fetch live data
    if "total" in user_msg and "candidate" in user_msg:
        cur.execute("SELECT COUNT(*) FROM candidates")
        total = cur.fetchone()[0]
        reply = f"Total candidates are {total}"

    elif "active" in user_msg:
        cur.execute("""
            SELECT COUNT(*) FROM candidates
            WHERE DATEDIFF(CURDATE(), enrollment_date) < 10
        """)
        active = cur.fetchone()[0]
        reply = f"Active candidates: {active}"

    elif "freezed" in user_msg:
        cur.execute("""
            SELECT COUNT(*) FROM candidates
            WHERE DATEDIFF(CURDATE(), enrollment_date) >= 10
        """)
        freezed = cur.fetchone()[0]
        reply = f"Freezed candidates: {freezed}"

    return jsonify({"reply": reply})


#LOGOUT
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')


#RUN

if __name__ == '__main__':
    app.run(debug=True)