# List of files

## winget_update_desired_ids.ps1
- Execute it: `.\winget_update_desired_ids.ps1`
- Loops through every folder in `<ATOMIC_RED_TEAM_FOLDER_NAME>\atomics` and executes the corrosponding MITRE Technique or Sub-Technique.
- INFO: Gets all the IDs from the `winget upgrade` and checks if there are entries that can be skipped
- IMPORTANT: To skip an entry the ID must be present in the array `$ignoreList` beforehand.

### Examples
- Found IDs + IDs in ignored

![Image](https://github.com/user-attachments/assets/6b85b36e-969e-4f72-82d3-ce0ec5203147)

- Found no IDs + IDs in ignored

![Image](https://github.com/user-attachments/assets/7c8e9a0e-36a9-4c95-80bb-05280ccd6cce)