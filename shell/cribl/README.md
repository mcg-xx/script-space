# INFO

## cribl_stream_onboarding.sh
* Onboarding single instance of Cribl Stream on a Linux host.
* Based on the following guideline provided by Cribl [Cribl - Edge - Installation](https://docs.cribl.io/edge/deploy-linux/)

## cribl_stream_removing.sh
* Stops and disables the service
* Removes the systemd unit
* Deletes the cribl user/group
* Removes installation and temporary files
* OPTIONAL: Creates a backup in '/root/cribl-backup-$(date +%Y%m%d-%H%M%S)'