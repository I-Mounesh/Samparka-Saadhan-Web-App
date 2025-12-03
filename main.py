import streamlit as st
import sqlite3
import hashlib
from datetime import datetime

# ------------- DATABASE UTILS ---------------- #

DB_NAME = "social_contact_app.db"

def get_connection():
    conn = sqlite3.connect(DB_NAME, check_same_thread=False)
    return conn

def init_db():
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            full_name TEXT,
            email TEXT,
            phone TEXT,
            city TEXT,
            country TEXT,
            profession TEXT,
            company TEXT,
            skills TEXT,
            bio TEXT,
            created_at TEXT,
            updated_at TEXT
        )
    """)
    conn.commit()
    conn.close()

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def create_user(username, password, full_name="", email=""):
    conn = get_connection()
    c = conn.cursor()
    created_at = datetime.utcnow().isoformat()
    try:
        c.execute("""
            INSERT INTO users (username, password_hash, full_name, email, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (username, hash_password(password), full_name, email, created_at, created_at))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def validate_login(username, password):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT password_hash FROM users WHERE username = ?", (username,))
    row = c.fetchone()
    conn.close()
    if row:
        stored_hash = row[0]
        return stored_hash == hash_password(password)
    return False

def get_user(username):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE username = ?", (username,))
    row = c.fetchone()
    conn.close()
    if not row:
        return None

    columns = [
        "username", "password_hash", "full_name", "email", "phone", "city", "country",
        "profession", "company", "skills", "bio", "created_at", "updated_at"
    ]
    return dict(zip(columns, row))

def update_user(username, **kwargs):
    allowed_fields = [
        "full_name", "email", "phone", "city", "country",
        "profession", "company", "skills", "bio"
    ]
    fields = []
    values = []
    for key, value in kwargs.items():
        if key in allowed_fields:
            fields.append(f"{key} = ?")
            values.append(value)

    if not fields:
        return

    values.append(datetime.utcnow().isoformat())  # updated_at
    values.append(username)

    conn = get_connection()
    c = conn.cursor()
    query = f"""
        UPDATE users
        SET {', '.join(fields)}, updated_at = ?
        WHERE username = ?
    """
    c.execute(query, tuple(values))
    conn.commit()
    conn.close()

def get_all_users(search_term=""):
    conn = get_connection()
    c = conn.cursor()
    if search_term:
        like_term = f"%{search_term}%"
        c.execute("""
            SELECT username, full_name, profession, company, city, country, email, skills
            FROM users
            WHERE username LIKE ?
               OR full_name LIKE ?
               OR profession LIKE ?
               OR company LIKE ?
               OR skills LIKE ?
        """, (like_term, like_term, like_term, like_term, like_term))
    else:
        c.execute("""
            SELECT username, full_name, profession, company, city, country, email, skills
            FROM users
        """)
    rows = c.fetchall()
    conn.close()
    return rows

# ------------- STREAMLIT APP ---------------- #

def init_session_state():
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
    if "username" not in st.session_state:
        st.session_state.username = None

def logout():
    st.session_state.authenticated = False
    st.session_state.username = None
    st.success("Logged out successfully.")
    st.experimental_rerun()

def signup_form():
    st.subheader("Create a new account")
    username = st.text_input("Username", key="signup_username")
    password = st.text_input("Password", type="password", key="signup_password")
    confirm_password = st.text_input("Confirm Password", type="password", key="signup_confirm_password")
    full_name = st.text_input("Full Name (optional)", key="signup_fullname")
    email = st.text_input("Email (optional)", key="signup_email")

    if st.button("Sign Up"):
        if not username or not password:
            st.error("Username and password are required.")
        elif password != confirm_password:
            st.error("Passwords do not match.")
        else:
            created = create_user(username, password, full_name, email)
            if created:
                st.success("Account created successfully! You can now log in.")
            else:
                st.error("Username already exists. Please choose another.")

def login_form():
    st.subheader("Log in to your account")
    username = st.text_input("Username", key="login_username")
    password = st.text_input("Password", type="password", key="login_password")

    if st.button("Login"):
        if validate_login(username, password):
            st.session_state.authenticated = True
            st.session_state.username = username
            st.success(f"Welcome back, {username}!")
            st.rerun()
        else:
            st.error("Invalid username or password.")

def profile_form():
    st.subheader("Your Profile")

    user = get_user(st.session_state.username)
    if not user:
        st.error("User not found in database.")
        return

    with st.form("profile_form"):
        st.markdown("### General Information")
        full_name = st.text_input("Full Name", value=user.get("full_name") or "")
        email = st.text_input("Email", value=user.get("email") or "")
        phone = st.text_input("Phone", value=user.get("phone") or "")
        city = st.text_input("City", value=user.get("city") or "")
        country = st.text_input("Country", value=user.get("country") or "")

        st.markdown("### Professional Details")
        profession = st.text_input("Profession / Role", value=user.get("profession") or "")
        company = st.text_input("Company / Organization", value=user.get("company") or "")
        skills = st.text_input("Skills (comma separated)", value=user.get("skills") or "")
        bio = st.text_area("Short Bio", value=user.get("bio") or "", height=120)

        submitted = st.form_submit_button("Save Profile")

        if submitted:
            update_user(
                st.session_state.username,
                full_name=full_name,
                email=email,
                phone=phone,
                city=city,
                country=country,
                profession=profession,
                company=company,
                skills=skills,
                bio=bio,
            )
            st.success("Profile updated successfully!")

def directory_view():
    st.subheader("Social Contact Directory")

    search_term = st.text_input("Search by name, username, profession, company or skills")
    users = get_all_users(search_term)

    if not users:
        st.info("No users found yet.")
        return

    for (username, full_name, profession, company, city,
         country, email, skills) in users:
        with st.expander(full_name or username):
            st.write(f"**Username:** {username}")
            if profession:
                st.write(f"**Profession:** {profession}")
            if company:
                st.write(f"**Company:** {company}")
            if city or country:
                st.write(f"**Location:** {city or ''} {', ' if city and country else ''}{country or ''}")
            if email:
                st.write(f"**Email:** {email}")
            if skills:
                st.write(f"**Skills:** {skills}")
                
def add_bg_from_url(image_url: str):
    st.markdown(
        f"""
        <style>
        .stApp {{
            background: url("{image_url}");
            background-size: cover;
            background-repeat: no-repeat;
            background-attachment: fixed;
        }}
        </style>
        """,
        unsafe_allow_html=True
    )
def main():
    add_bg_from_url("https://wallpapercave.com/wp/wp9161712.jpg")
    st.set_page_config(
        page_title="Samparka Saadhan",
        page_icon="👥",
        layout="centered"
    )

    init_db()
    init_session_state()

    st.title("👥 Samparka Saadhan")
    st.write("A simple app where people can **log in** and save their **general & professional details**.")

    # Sidebar navigation
    with st.sidebar:
        st.header("Navigation")

        if st.session_state.authenticated:
            st.markdown(f"**Logged in as:** `{st.session_state.username}`")
            selected_page = st.radio(
                "Go to",
                ["My Profile", "Directory"],
                index=0
            )
            st.button("Logout", on_click=logout)
        else:
            selected_page = st.radio(
                "Go to",
                ["Login", "Sign Up"],
                index=0
            )

    # Main content
    if not st.session_state.authenticated:
        if selected_page == "Login":
            login_form()
        elif selected_page == "Sign Up":
            signup_form()
    else:
        if selected_page == "My Profile":
            profile_form()
        elif selected_page == "Directory":
            directory_view()

if __name__ == "__main__":
    main()
