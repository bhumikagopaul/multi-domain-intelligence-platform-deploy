import bcrypt
import logging

def generate_hash(psw):
    """Generate a secure hash for a given password with a generated salt using bcrypt."""

    try:
        byte_psw = psw.encode('utf-8')              # convert given password to bytes
        salt = bcrypt.gensalt()                     # generate random salt
        hash = bcrypt.hashpw(byte_psw, salt)        # hash password with salt
        return hash.decode('utf-8')                 # return hashed password converted to string
    except Exception as e:
        logging.error(f"Failed to generate password hash: {e}")
        return None

def is_valid_hash(psw, hash):
    """Verify if a plain text password matches a stored bcrypt hash.""" 
    
    try:
        hash_ = hash.encode('utf-8')                 # convert stored hashed password to bytes
        byte_psw = psw.encode('utf-8')               # convert entered password to bytes
        is_valid = bcrypt.checkpw(byte_psw, hash_)   # True if they both match, otherwise False
        return is_valid
    except (ValueError, TypeError) as e:
        logging.error(f"Invalid password hash: {e}")
        return False