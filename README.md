# CW2_CST1510_M01097795
Project for CST1510 Coursework 2

## Live Application

[Open Multi-Domain Intelligence Platform](multi-domain-intelligence-platform-deploy-gebwakmfje5wasvpblpt.streamlit.app)

## Overview 
The Multi-Domain Intelligence Platform is a secure Python application developed for CST1510 Coursework 2. It demonstrates the integration of cybersecurity, database management, artificial intelligence, and data analysis within a single application.

The platform uses modern Python libraries and secure development practices, including:

- **bcrypt** for password hashing
- **SQLite** for data storage
- **pandas** for CSV migration and queries
- **Streamlit** for the interactive dashboard
- **Groq API** for AI-powered assistance

## Features
- User registration and login with hashed passwords
- SQLite database with CRUD operations
- Migration of CSV datasets into the database
- Modular Python package structure (`app_model/`)
- Streamlit dashboard with dataset visualisation
- Session management for login state
- Integrated AI assistant
- User profile management
- Email notifications using Gmail SMTP (optional)

## GitHub Repository
The project repository is publicly available at:

https://github.com/bhumikagopaul/CW2_CST1510_M01097795

To clone the repository:
```bash
git clone https://github.com/bhumikagopaul/CW2_CST1510_M01097795.git

cd CW2_CST1510_M01097795
```

## Requirements
Before running the project, ensure you have the following installed:

- Python 3.10 or higher
- pip (Python package manager)
- Internet connection (for Groq API integration)
- A Groq API key
- (Optional) Gmail account with an App Password if email functionality is tested

## Setup and Running Instructions
### 1. Create a virtual environment
Windows
```bash
python -m venv .venv
.venv\Scripts\activate
```
Mac/Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure environment Variables
The application uses environment variables stored in a `.env` file.

A template file named `.env.example` is included in the repository. Copy this file and rename it to `.env`:

Windows:
```bash
copy .env.example .env
```

Mac/Linux:
```bash
cp .env.example .env
```

Then update the values inside `.env` with your own credentials.

Example:

GROQ_API_KEY=your_groq_api_key

ADMIN_SECRET=your_admin_secret_key

EMAIL_ADDRESS=your_email@gmail.com

EMAIL_PASSWORD=your_gmail_app_password

#### Notes

- `GROQ_API_KEY` is optional; without it, the AI Assistant page is unavailable.
- `ADMIN_SECRET` is required only when registering an administrator account. In the video demonstration, a sample ADMIN_SECRET is used for illustrative purposes. When running the project, create your own secure value in the .env file.
- `EMAIL_ADDRESS` and `EMAIL_PASSWORD` are only required for email notifications and this is optional. If they are omitted, the rest of the application will continue to function normally.

### 4. Database Setup
No manual database setup is required.

The SQLite database file is created and managed automatically by the application when required.

The application handles database tables and operations internally.

### 5. Running the project
#### Run the Streamlit Application
After completing the insta
Launch the Streamlit application using:
```bash
streamlit run Home.py   # full requirements of the coursework
```
The Streamlit web application will automatically open in your default web browser.

#### Run the Command Line Interface (CLI)
After completing Steps 1–5 above, run:
```bash
python -m main_flat_file   # (covers up to Video 02 of the specification)
python -m main             # (covers up to Video 04 of the specification)
```
This launches the command-line version of the application.

## Project structure
```
CW2_CST1510_M01097795/
│
├── app_model/
│   ├── __init__.py
│   ├── db.py
│   ├── schema.py
│   ├── users.py
│   ├── cyber_incidents.py
│   ├── it_tickets.py
│   └── metadatas.py
│
├── pages/
│   ├── 0_Login_or_Register.py
│   ├── 1_Dashboard.py
│   ├── 2_Cyber_Incidents.py
│   ├── 3_Datasets_Metadata.py
│   ├── 4_IT_Tickets.py
│   ├── 5_AI_Assistant.py
│   ├── 6_Account_Settings.py
│   └── 7_Help_or_Info.py
│
├── DATA/
│   ├── cyber_incidents.csv
│   ├── datasets_metadata.csv
│   ├── it_tickets.csv
│   ├── project_data.db
│   └── users.txt
│
├── assets/
│   └── streamlit_app_background.avif
│
├── hashing.py
├── Home.py       # Streamlit entry point
├── main.py       # CLI entry point
│
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md 
```

## Important Notes
The submitted project does not include the .env file because it contains private credentials.
You must create their own .env file using the provided .env.example template before running the application.
A personal Groq API key is required to test AI functionality.
Gmail SMTP credentials are optional and only required for testing email notifications.
The SQLite database setup is handled automatically by the application.

## Deployment notes (Streamlit Community Cloud + Supabase)

- User accounts are stored persistently in Supabase. The local SQLite database is used only to rebuild the sample analytics tables from the CSV files when the hosting container starts.
- Run `SUPABASE_SETUP.sql` once in the Supabase SQL Editor.
- In Streamlit Community Cloud, add `SUPABASE_URL` and `SUPABASE_SECRET_KEY` under App settings > Secrets. Add `ADMIN_SECRET` only if administrator self-registration is needed. `GROQ_API_KEY`, `EMAIL_ADDRESS`, and `EMAIL_PASSWORD` are optional.
- Never commit Supabase keys, `.env`, `DATA/project_data.db`, or legacy user files.

- Public password-reset-by-email is disabled because the original form did not verify email ownership. Signed-in users can change their password in Account Settings; an administrator must assist with forgotten passwords.
