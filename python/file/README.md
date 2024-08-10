# Usage
## Encryption
1. Start script:

    ```
    python crypt_file.py encrypt <path_to_file>
    ```

2. Define decryption password output (File/Console)
    
    2.1 File name (Default):

    ```
    secrets_YYYYmmdd_HHMMSS.key
    ```

    2.2 File name (Non default):
    
    ```
    other_filename_YYYYmmdd_HHMMSS.key
    ```

## Decryption
1. Start script:

    ```
    python crypt_file.py decrypt <path_to_file>
    ```

2. Paste in decryption password

## Test files
* test_X.txt is before encryption
* test_X_enc.txt is after encryption (128 password length || 2_000_000 iterations)