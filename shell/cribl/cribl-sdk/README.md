INFO:
- Cribl control plane SDK installed from [Link SDK](https://github.com/criblio/cribl_control_plane_sdk_python)
- Minimum Python 3.11+ (Preferred 3.12+)
- See [requirements.txt](requirements.txt) for needed python libraries
    - External libraries that will/must be installed: `python-dotenv` + `PyYAML` + `cribl-control-plane`

TODO:
- Add sources.yaml support to argparse (Default: source.yaml in current directory)
- Make it more flexible, regarding new types for source and destination (Should be able to list all available and check it then if that type even exists)
- Add deletion to argparse (Only as a flag. When it finds it based on the same name and same port it should be deleted)
    - Add "are you sure?" user input and show entries which will be deleted