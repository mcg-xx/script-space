# INFO

## cribl_stream_onboarding.sh
* Onboarding single instance of Cribl Stream on a Linux host.
* Based on the following guideline provided by Cribl [Cribl - Edge - Installation](https://docs.cribl.io/edge/deploy-linux/)

## cribl_stream_removing.sh
* Stops + Uninstalls Cribl Stream from the system (Temp directory + User + Group + Systemd autostart + Kill process on port)
* Creates a backup in '$HOME/cribl-backup-$(date +%Y%m%d-%H%M%S)'