# Usage
## Prerequisite
1. Install requirements
    
    ```
    pip install -r requirements.txt
    ```


## Encryption
1. Start script:

    ```
    python crypt_file.py encrypt <path_to_file>
    ```

2. Define decryption password output (File/Console)
    
    - 2.1 File name:

        - 2.1.1 File name (Default):
        ```
        secrets_YYYYmmdd_HHMMSS.key
        ```

        - 2.1.2 File name (Non default):
        ```
        other_filename_YYYYmmdd_HHMMSS.key
        ```

        2.1.3 Warning:
        - Every file ends with ".key"
        - File name: "secret_test.txt" will be transformed to "secret_test.key"

   The password file is created with restricted permissions and is never
   overwritten. If a timestamped name already exists, a numeric suffix is
   added before `.key`.

   The input file is replaced only after encryption completes successfully.
   Symbolic links and files with multiple hard links are rejected to avoid
   leaving another path to the original content.

## Decryption
1. Start script:

    ```
    python crypt_file.py decrypt <path_to_file>
    ```

2. Paste in decryption password

   A wrong password or damaged encrypted file leaves the input unchanged.

## Test files
* test_X.txt is before encryption
* test_X_enc.txt is after encryption (128 password length || 2_000_000 iterations)
