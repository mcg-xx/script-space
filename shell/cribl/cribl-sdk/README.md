INFO:
- Cribl control plane SDK installed from [Link SDK](https://github.com/criblio/cribl_control_plane_sdk_python)
- Minimum Python 3.11+ (Preferred 3.12+)
- See [requirements.txt](requirements.txt) for needed python libraries
    - External libraries that will/must be installed: `python-dotenv` + `PyYAML` + `cribl-control-plane`
- Current capabilities:

    ```
    usage: script_v3.py [-h] [-e FILE] [-s FILE] [-d [FILE]]

    Create or delete Cribl sources from a YAML configuration. Supports interactive authentication or via .env file. When nothing is provided it tries to onboard from the './sources.yaml' file and uses interactive authentication

    options:
    -h, --help                      show this help message and exit
    -e FILE, --env-file FILE        .env file containing: 'ONPREM_USERNAME', 'ONPREM_PASSWORD' and 'ONPREM_CRIBL_URL' (E.g: 'http://192.168.111.111:9000')
    -s FILE, --sources-file FILE    Path to the YAML file containing source definitions. Required for delete mode; defaults to ./sources.yaml for create mode.
    -d [FILE], --delete [FILE]      Delete matching sources from the specified YAML file instead of creating them. Usage: --delete ./sources.yaml
    ```

TODO:
- Add deletion to argparse (Only as a flag. When it finds it based on the same name and same port it should be deleted). Add "are you sure?" user input and show entries which will be deleted
- Make it more flexible, regarding new types for source and destination (Should be able to list all available types and check it then if that type even exists)