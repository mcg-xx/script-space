import getpass
import os
import secrets
import string
import sys
from datetime import datetime
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

#####################
##### VARIABELS #####
#####################

password_length = 128  # Length of the password for decryption
key_derivation_iterations = 2_000_000  # High iterations number (Bigger => Better => Needs more time encrypting/decrypting)
default_filename = "secrets.key"  # Default file name of the secret (Only for saving secrets as a file)

#####################
####### LOGIC #######
#####################

def generate_random_password(password_length):
    characters = string.ascii_letters + string.digits + string.punctuation
    password = ''.join(secrets.choice(characters) for _ in range(password_length))
    return password

def derive_key(password, salt, key_derivation_iterations):
    # PBKDF2HMAC (Key Derivation Function)
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA512(),
        length=32,
        salt=salt,
        iterations=key_derivation_iterations,
        backend=default_backend()
    )
    return kdf.derive(password.encode())

def encrypt_file(filename, password):
    salt = os.urandom(16)
    key = derive_key(password, salt, key_derivation_iterations)
    iv = os.urandom(12)  # Initialization vector

    with open(filename, "rb") as file:
        file_data = file.read()

    encryptor = Cipher(
        algorithms.AES(key),
        modes.GCM(iv),
        backend=default_backend()
    ).encryptor()

    encrypted_data = encryptor.update(file_data) + encryptor.finalize()

    with open(filename, "wb") as file:
        # Save Salt, iv and tag together with the encrypted file
        file.write(salt + iv + encryptor.tag + encrypted_data)

def decrypt_file(filename, password):
    with open(filename, "rb") as file:
        file_data = file.read()

    salt = file_data[:16]
    iv = file_data[16:28]
    tag = file_data[28:44]
    encrypted_data = file_data[44:]

    key = derive_key(password, salt, key_derivation_iterations)

    decryptor = Cipher(
        algorithms.AES(key),
        modes.GCM(iv, tag),
        backend=default_backend()
    ).decryptor()

    try:
        decrypted_data = decryptor.update(encrypted_data) + decryptor.finalize()
    except Exception as e:
        print("Encryption failed. Wrong password or broken file?")
        sys.exit(1)

    with open(filename, "wb") as file:
        file.write(decrypted_data)

def get_timestamped_filename(base_filename):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    name, ext = os.path.splitext(base_filename)
    return f"{name}_{timestamp}{ext}"

def save_password_to_file(secrets_file_name,_password):
    # Use the timestamped filename for saving the password
    secrets_file_name = get_timestamped_filename(secrets_file_name)
    with open(secrets_file_name, "w") as file:
        file.write(_password)
    print(f"Password saved to {secrets_file_name}")

def start_file_encryption(_filename, _password):
    print(f"Starting encryption ...")
    encrypt_file(_filename, _password)
    print(f"File \"{_filename}\" got successfully encrypted.")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("\n######################################\n")
        print("""--- Encrypt ---
            \n1. Start script:
            \npython crypt_file.py encrypt <path_to_file>
            \n2. Save password
            \n3. Define decryption password output (File/Console)
            \n
            """)
        print("""--- Decrypt ---
            \n1. Start script:
            \npython crypt_file.py decrypt <path_to_file>
            \n2. Paste in password
            """)
        print("######################################\n")
        sys.exit(1)

    action = sys.argv[1]
    filename = sys.argv[2]

    if action == "encrypt":
        # Generate random password
        password = generate_random_password(password_length)

        # Ask user where to output the password
        output_choice = input("Do you want to save the password to a file or print it to the console? ([f]ile/[c]onsole): ").strip().lower()

        if output_choice in ["file", "f"]:
            secrets_file_name = input(f"Enter the filename to save the password (Empty for default: {default_filename}): ").strip()
            
            if not secrets_file_name:
                secrets_file_name = default_filename
            elif '.' in secrets_file_name:
                secrets_file_name = secrets_file_name.split('.')[0] + ".key"
            
            save_password_to_file(secrets_file_name, password)
            start_file_encryption(filename, password)
            
        elif output_choice in ["console", "c"]:
            print(f"Use this password to decrypt the file \"{filename}\":\n\n{password}\n")
            start_file_encryption(filename, password)
        else:
            print("Invalid choice. Password will not be saved.")
        
    elif action == "decrypt":
        get_password = getpass.getpass(prompt="Password: ")
        password = get_password
        decrypt_file(filename, password)
        print(f"File {filename} decrypted.")
    else:
        print("Error. Use 'encrypt' or 'decrypt'.")
        sys.exit(1)
