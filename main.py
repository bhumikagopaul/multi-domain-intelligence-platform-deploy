# CLI entry point for flat-file and database execution modes.

import sqlite3
import re
import logging
import pwinput
import os

from hashing import generate_hash, is_valid_hash
from app_model.db import get_connection
from app_model.users import User, add_user, get_user, get_email_user, update_failed_attempts, lock_account
from app_model.schema import create_user_table

ADMIN_SECRET = os.environ.get("ADMIN_SECRET")  # stored the secret key as an environment variable. safer than hardcoding it.
ALLOWED_ROLES = ["USER", "ADMIN"]   # list of allowed roles - constant

# Configuring logging
logging.basicConfig(
    level=logging.INFO,   # minimum severity level of messages to be shown
    format="%(asctime)s - %(levelname)s - %(message)s",   # timestamp of log creation - severity level - error message
    datefmt="%Y-%m-%d %H:%M:%S"   # removed milliseconds in timestamp
)


# Validation functions
def is_valid_name(name):
    """Verify if a name entered by user is valid. Returns a tuple in the format (boolean, message)."""

    if not name:
        return False, "Name cannot be empty."
    if not (3 <= len(name) <= 20):
        return False, "Name must be between 3 and 20 characters."
    if not re.fullmatch(r"^[A-Za-z0-9_]+$", name):
        return False, "Name can only contain letters, digits, or underscores."
    return True, "Valid name."

def is_valid_password(password):
    """Verify if a password entered by the user is valid. Returns a tuple in the format (boolean, message)."""

    if not password:
        return False, "Password cannot be empty."
    if len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not re.search(r"[A-Z]", password):
        return False, "Password must contain at least one uppercase letter."
    if not re.search(r"[a-z]", password):
        return False, "Password must contain at least one lowercase letter."
    if not re.search(r"[0-9]", password):
        return False, "Password must contain at least one digit."
    if not re.search(r"[!@#$&*?_]", password):
        return False, "Password must contain at least one special character (!, @, #, $, &, *, ?, _)"
    return True, "Valid password."

def is_valid_role(role):
    """Verify if a password entered by the user is valid. Returns a tuple in the format (boolean, message)."""

    if not role:
        return False, "Role cannot be empty."
    if role.upper() not in ALLOWED_ROLES:
        return False, f"Role must be one of: {','.join(ALLOWED_ROLES)}"
    return True, "Valid role."

def is_valid_email(email):
    """Verify if an email address entered by the user is valid. Returns a tuple in the format (boolean, message)."""

    if not email:
        return False, "Email address cannot be empty."
    if not re.fullmatch(r"^[\w\.-]+@[\w\.-]+\.\w+$", email):   
        # email format: words(s)/./-(username) followed by @ followed by words(s)/./-(domain name) followed by . followed by word (top-level domain)
        return False, "Invalid email address format."
    return True,"Valid email address."

def is_valid_phone(phone):
    """Verify if a phone number entered by the user is valid. Returns a tuple in the format (boolean, message)."""

    if not phone:
        return False, "Phone number cannot be empty."
    if not re.fullmatch(r"^\+\d{1,3}\d{7,12}$", phone):
        # phone format: + followed by 1-3 digit(s) (country code) followed by 7-12 digits (subscriber number)
        return False, "Phone number must include country code (e.g. +2301234567)."
    return True, "Valid phone number."


# Password strength meter functions
def password_strength(password):
    """Return a strength score (0-5) based on length, case, digits, and special characters."""

    score = 0
    if len(password) >= 8:               # score + 1 if password length >= 8
        score += 1
    if re.search(r"[A-Z]", password):    # score + 1 if password has an uppercase character
        score += 1
    if re.search(r"[a-z]", password):    # score + 1 if password has a lowercase character
        score += 1
    if re.search(r"\d", password):       # score + 1 if password has a digit 0-9
        score += 1
    if re.search(r"[@#$%!]", password):  # score + 1 if password contains @, #, $, %, or !
        score += 1
    return score

def password_strength_label(score):
    """Return a label ('Weak', 'Medium', 'Strong') based on password strength score."""

    if score <= 2:
        return "Weak"
    elif score <= 4:
        return "Medium"
    else:
        return "Strong"


def register_user(conn):
    """Register a new user by saving their username and hashed password in users table. If role ADMIN is chosen, a secret key is required to go further."""

    # Looping until a valid name is entered
    while True:
        name = input("\nEnter your name: > ")
        valid, msg = is_valid_name(name)
        if not valid:
            print(msg)
            continue
        try:
            if get_user(conn, name):
                    print(f"Invalid name! {name} has already been taken.")
                    continue
        except sqlite3.Error as e:
            logging.error(f"Database error checking username: {e}")
            print("Error while checking username.")
            return
        break   # valid unique name entered

    # Looping until a valid email address is entered
    while True:
        email = input("\nEnter your email address: > ")
        valid, msg = is_valid_email(email)
        if not valid:
            print(msg)
            continue
        try:
            if get_email_user(conn, email):
                    print(f"Invalid email address! {email} has already been taken.")
                    continue
        except sqlite3.Error as e:
            logging.error(f"Database error checking username: {e}")
            print("Error while checking email address")
            return
        break   # valid email address entered

    # Looping until a valid phone number is entered
    while True:
        phone = input("Enter your phone number (+countrycode): > ")
        valid, msg = is_valid_phone(phone)
        if not valid:
            print(msg)
            continue
        break   # valid phone number entered

    # Looping until a valid password is entered
    while True:
        password = pwinput.pwinput("\nEnter your password: > ")
        valid, msg = is_valid_password(password)
        if not valid:
            print(msg)
            continue
        password_again = pwinput.pwinput("Enter your password again: > ")
        if password_again != password:
            print("Passwords do not match. Please try again!")
            continue
        # Displaying password strength
        print(f"Password strength: {password_strength_label(password_strength(password))}")
        break

    # Looping until a valid role is entered
    while True:
        role = input("\nEnter your role (USER or ADMIN): > ").upper()
        valid, msg = is_valid_role(role)
        if not valid:
            print(msg)
            continue
        if role == "ADMIN":
            secret_key = pwinput.pwinput("Enter the admin secret key: > ")
            if secret_key != ADMIN_SECRET:  
                print("Invalid admin secret key. Registration denied.")
                logging.warning(f"Failed admin registration attempt for {name}.")
                return   # abort registration
        break   # valid role and, if admin, secret key entered
    print()

    # Hashing the password entered by the user 
    hash_password = generate_hash(password)
    # Adding the user to the table users
    add_user(conn, User(None, name, hash_password, role, email, phone, 0, 0, None))
    print("User successfully registered!")

def login_user(conn):
    """Attempt to log in a user by verifying their password against that stored in users table"""

    name = input("\nEnter your name: > ")
    password = pwinput.pwinput("Enter your password: > ")
    try:
        user = get_user(conn, name)
        if user.is_locked():
            print("Account locked. Contact admin.")
            return None
        if name == user.username and is_valid_hash(password, user.password_hash):
            print(f"\nWelcome {name}!")
            logging.info(f"User logged in with role {user.role}.")
            return user.role   # return the role for output instead of true
        else:
            print("Incorrect Login.")
            # Calling update_failed_attempts to increment failed_attempts by 1
            success, message = update_failed_attempts(conn, user)
            # Checking if user has failed login attempts 3 times or more
            if user.failed_attempts >= 3:
                # Calling lock_account() to set locked to 1 to indicate that the account is locked
                suc, msg = lock_account(conn, user)
                print(msg)
            else:
                print(message)
            return None
    except sqlite3.Error as e:
        print("Login failed.")
        logging.error(f"Database error during login: {e}")
        return None
    except Exception as e:
        print("An unexpected error occurred.")
        logging.error(f"Unexpected error during login: {e}")
        return None


# ----------------------------
# Video 02 - User Registration & Login (Flat File) Functions
# (kept for correction purposes, now redundant)
# the suffix _flat_file has been added to the function names to avoid conflicts with the functions above

def register_user_flat_file():
    """Register a new user by saving their details in users.txt"""

    # Field profile_picture not added to users.txt to match users table, as it is complicated to pass a picture in the terminal.

    # Looping until a valid name is entered
    while True:
        name = input("\nEnter your name: > ")
        valid, msg = is_valid_name(name)
        if not valid:
            print(msg)
            continue
        try:
            with open("DATA/users.txt", "r", encoding="utf-8") as f:
                users = f.readlines()
                existing_names = []
                for user in users:
                    user_name, user_hash, user_role, email, phone, failed_attempts, locked = user.strip().split(",")
                    existing_names.append(user_name)
                if name in existing_names:
                    print(f"Invalid name! {name} has already been taken.")
                    continue
        except FileNotFoundError:
            pass   # no file created yet
        break   # valid unique name entered

    # Looping until a valid email address is entered
    while True:
        email = input("\nEnter your email address: > ")
        valid, msg = is_valid_email(email)
        if not valid:
            print(msg)
            continue
        try:
            with open("DATA/users.txt", "r", encoding="utf-8") as f:
                users = f.readlines()
                existing_emails = []
                for user in users:
                    user_name, user_hash, user_role, user_email, phone, failed_attempts, locked = user.strip().split(",")
                    existing_emails.append(user_email)
                if email in existing_emails:
                    print(f"Invalid email address! {email} has already been taken.")
                    continue
        except FileNotFoundError:
            pass   # no file created yet
        break   # valid email address entered

    # Looping until a valid phone number is entered
    while True:
        phone = input("Enter your phone number (+countrycode): > ")
        valid, msg = is_valid_phone(phone)
        if not valid:
            print(msg)
            continue
        break   # valid phone number entered

    # Looping until a valid password is entered
    while True:
        password = pwinput.pwinput("\nEnter your password: > ")
        valid, msg = is_valid_password(password)
        if not valid:
            print(msg)
            continue
        password_again = pwinput.pwinput("Enter your password again: > ")
        if password_again != password:
            print("Passwords do not match. Please try again!")
            continue
        print(f"Password strength: {password_strength_label(password_strength(password))}")
        break   # valid password entered and both attempts match

    # Looping until a valid role is entered
    while True:
        role = input("\nEnter your role (USER or ADMIN): > ").upper()
        valid, msg = is_valid_role(role)
        if not valid:
            print(msg)
            continue
        if role == "ADMIN":
            secret_key = pwinput.pwinput("Enter the admin secret key: > ")
            if secret_key != ADMIN_SECRET:  
                print("Invalid admin secret key. Registration denied.")
                logging.warning(f"Failed admin registration attempt for {name}.")
                return   # abort registration
        break   # valid role and, if admin, secret key entered

    # Hashing the password entered
    hash_password = generate_hash(password)
    try:   # exception handling to catch any errors when writing to users.txt
        with open('DATA/users.txt', 'a', encoding="utf-8") as f:            # open file in append mode; using UTF-8 encoding for consistent character handling
            # Adding the user to users.txt
            f.write(f"{name},{hash_password},{role},{email},{phone},0,0\n")
        print(f"{name} {role} successfully registered!")
    except Exception as e:
        print(f"An error occurred while saving {name} {role}.")

def login_user_flat_file():
    """Attempt to log in a user by verifying their password against that stored in users.txt"""

    name = input("Enter your name: > ")
    password = pwinput.pwinput("Enter your password: > ")

    try:
        with open('DATA/users.txt', 'r', encoding="utf-8") as f:        # open file in read mode
            users = f.readlines()

        updated_users = []  # temporary list that will hold the new user details of all users after the login attempt
        role = None

        # Looping through each line in users.txt
        for user in users:
            user_name, user_hash, user_role, user_email, user_phone, user_attempts, user_locked = user.strip().split(',', 6)   # split line into username and hash. max 6 splits.
            attempts, locked = int(user_attempts), int(user_locked)
            # Checking if the name entered matches that in users.txt
            if name == user_name:
                if locked == 1:   # name matches and account is locked
                    print("Account locked. Contact admin.")
                    logging.warning(f"Locked account login attempt: {name}")
                elif is_valid_hash(password, user_hash):  # name and password matches
                    print(f"Welcome {user_name}!")
                    attempts = 0  # reset on success
                    role = user_role
                else:  # name matches, user is unlocked, but password does not match = incorrect login
                    attempts += 1
                    print(f"Incorrect login. {3 - attempts} attempt(s) left.")
                    logging.warning(f"Failed login attempt for {name}")
                    if attempts >= 3:
                        locked = 1
                        print("Account locked due to too many failed attempts.")
                # Adding the user to updated_users with the updated attempts/locked values
                updated_users.append(f"{user_name},{user_hash},{user_role},{user_email},{user_phone},{attempts},{locked}\n")
            else:  # current line in users.txt is not the target record, appending it directly
                updated_users.append(user)

        # Rewrite file with updated attempts/lock status
        with open('DATA/users.txt', 'w', encoding="utf-8") as f:
            f.writelines(updated_users)

        return role
    except FileNotFoundError:
        print("No users registered yet.")  # file does not exist yet
        logging.error("File does not exist.")
        return None
    except Exception as e:
        print("An unexcpected error occurred.")
        logging.error(f"Flat file login error: {e}")
        return None
    
def main_flat_file():
    """CLI menu for registration and login (flat-file version)."""

    while True:
        print("\n1. To Register\n2. To Log in\n3. To Exit")
        choice = input("Enter choice (1-3): > ")
        if choice == '1':
            register_user_flat_file()
        elif choice == '2':
            role = login_user_flat_file()
            if role: 
                print(f"Login successful!\nRole: {role}")
        elif choice == '3':
            print('Goodbye!'); break
        else:
            print("Invalid choice. (1-3).")

# End of Video 02 functions
# ----------------------------


def main():
    """CLI menu for registration and login (database version)."""
    
    try:
        with get_connection() as conn:
            create_user_table(conn)   # creates the table users if it does not exist

            while True:
                print("\n\n1. To Register\n2. To Log in\n3. To Exit")
                choice = input("Enter choice (1-3): > ")

                if choice == '1':
                    try:
                        register_user(conn)
                    except sqlite3.Error as e:
                        print("Registration failed.")
                        logging.error(f"Registration failed: {e}")

                elif choice == '2':
                    role = login_user(conn)
                    if role: 
                        print(f"Login successful!\nRole: {role}")

                elif choice == '3':
                    print('Goodbye!')
                    logging.info("User exited.")
                    break
                else:
                    print("Invalid choice. Enter 1, 2, or 3.")
                    logging.warning(f"Invalid menu choice entered: {choice}.")
    except sqlite3.Error as e:
        print("Could not connect to database.")
        logging.error(f"Database connection failed: {e}")
    except Exception as e:
        print("Unexpected error occurred at startup.")
        logging.error(f"Unexpected startup error: {e}")

if __name__ == '__main__':
    main_flat_file()