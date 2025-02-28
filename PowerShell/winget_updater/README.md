# List of files

## winget_update_desired_ids.ps1
- Execute it: `.\winget_update_desired_ids.ps1`
- IMPORTANT: To skip an entry the ID must be present in the array `$ignoreList` beforehand.
- INFO: Gets all the IDs from the `winget upgrade` command and checks if there are entries that can be skipped based on the entries in the `$ignoreList` array.

### Examples
- Found IDs + IDs in ignored

![Image](https://github.com/user-attachments/assets/6b85b36e-969e-4f72-82d3-ce0ec5203147)

- Found no IDs + IDs in ignored

![Image](https://github.com/user-attachments/assets/7c8e9a0e-36a9-4c95-80bb-05280ccd6cce)

- Successfull installations

![Image](https://github.com/user-attachments/assets/34a0df1f-f579-4eec-8dea-f857686baba3)