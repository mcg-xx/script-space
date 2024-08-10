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

## Decryption
1. Start script:

    ```
    python crypt_file.py decrypt <path_to_file>
    ```

2. Paste in decryption password

## Test files
* test_X.txt is before encryption
* test_X_enc.txt is after encryption (128 password length || 2_000_000 iterations)