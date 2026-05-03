#!/bin/bash
###### SCRIPT START ######
#################################
# OUTPUT VARIABLES #

# colors
red=`tput setaf 1`
bright_red=`tput setaf 196`
blue=`tput setaf 6`
green=`tput setaf 10`
reset=`tput sgr0`

#################################
# HANDLE -y FLAG (AUTO CONFIRM) #
AUTO_YES=false
NEW_ARGS=()

for arg in "$@"; do
    if [ "$arg" == "-y" ]; then
        AUTO_YES=true
    else
        NEW_ARGS+=("$arg")
    fi
done

# Replace positional parameters without -y
set -- "${NEW_ARGS[@]}"

#################################
# GENERAL OUTPUT #
echo 
echo "#############################################"
echo "${bright_red}IMPORTANT: The script stops all containers!!!${reset}"
echo "Add the IDs (container, image, network) or names (volume) to the corrosponding IGNORED_ variable"
echo
echo "Usage: $0 [-y] alldata | onlycontainers | onlynetworks | onlyimages | onlyvolumes"
echo "Parameters can be combined, e.g.: $0 onlynetworks onlyimages"
echo "#############################################"
echo 

#################################
# USER INPUT (SKIPPED WITH -y) #
if [ "$AUTO_YES" = false ]; then
    echo "To continue type in [yY]. To abort type in [nN]."
    echo

    while true; do
        read userInput
        case $userInput in
            [Yy])
                echo
                echo "${green}Continue...${reset}"
                sleep 1
                echo
                break
                ;;
            [Nn])
                echo
                echo "Cancel script."
                echo
                exit 0
                ;;
            *)
                echo "${bright_red}Unknown input. Please type in 'y' or 'Y' or 'n' or 'N'.${reset}"
                ;;
        esac
    done
else
    echo "${green}Auto-confirm enabled (-y). Continuing...${reset}"
    sleep 1
    echo
fi

#################################
# COUNT OF PARAMETERS #
# INFO: -lt 1 = 0 => At least one should be given
# INFO: -gt 3 = More than three is unecessary
if [ "$#" -lt 1 ] || [ "$#" -gt 3 ]; then
    echo "Usage: $0 [-y] alldata | onlycontainers | onlynetworks | onlyimages | onlyvolumes"
    echo "Parameters can be combined, e.g.: $0 onlynetwork onlyimages"
    exit 1
fi

#################################
# VALID PARAMETERS #
valid_params="alldata onlycontainers onlynetworks onlyimages onlyvolumes"
for param in "$@"; do
    if [[ ! " $valid_params " =~ " $param " ]]; then
        echo "${bright_red}Error: Invalid parameter '$param'. Valid parameters are: $valid_params${reset}"
        exit 1
    fi
done

###### VARIABLES ######
#################################
IGNORED_CONTAINERS_ID=()
IGNORED_IMAGES_ID=()
IGNORED_DOCKER_NETWORKS_NAMES=("bridge" "host" "none")
IGNORED_NETWORKS_ID=()
IGNORED_VOLUMES_NAMES=()

###### STOP ALL CONTAINERS ######
#################################
if [ "$(docker ps -q)" ]; then
    docker stop $(docker ps -q)
    sleep 2
fi

###### FUNCTIONS ######
#################################

# CONTAINERS #
func_only_containers() {
    containers=$(docker ps -aq)

    if [ -z "$containers" ]; then
        echo "Container has no data."
    fi
    
    for container in $containers; do
        if [[ " ${IGNORED_CONTAINERS_ID[@]} " =~ " $container " ]]; then
            echo "Ignoring container: $container"
        else
            echo "Deleting container: $container"
            docker rm -f "$container"
        fi
    done
    
    echo
    echo "${blue}#######################${reset}"
    echo "${blue}CONTAINER(S) FINISHED!${reset}"
    echo "${blue}#######################${reset}"
    echo
}

# IMAGES #
func_only_images() {
    images=$(docker images --format '{{.ID}}')

    if [ -z "$images" ]; then
        echo "Image has no data."
    fi

    for image in $images; do
        if [[ " ${IGNORED_IMAGES_ID[@]} " =~ " $image " ]]; then
            echo "Ignoring image: $image"
        else
            echo "Deleting image: $image"
            docker rmi -f "$image"
        fi
    done

    echo
    echo "${blue}#######################${reset}"
    echo "${blue}IMAGE(S) FINISHED!${reset}"
    echo "${blue}#######################${reset}"
    echo
}

# NETWORKS #
func_only_networks() {
    networks=$(docker network ls --format '{{.ID}} {{.Name}}')
    networks_docker=false
    networks_docker_counter=0

    while read -r network_id network_name; do
        if [[ " ${IGNORED_NETWORKS_ID[@]} " =~ " $network_id " ]]; then
            echo "Ignoring network: $network_name"
        elif [[ " ${IGNORED_DOCKER_NETWORKS_NAMES[@]} " =~ " $network_name " ]]; then
            ((networks_docker_counter++))
            if [ $networks_docker_counter -eq 3 ]; then
                networks_docker=true
            fi
        else
            echo "Deleting network: $network_name ($network_id)"
            docker network rm "$network_id"
        fi
    done <<< "$networks"
    
    if [ "$networks_docker" = true ] && [ "${#IGNORED_NETWORKS_ID[@]}" -eq 0 ]; then
        echo "Networks has no data."
    fi
    
    echo
    echo "${blue}#######################${reset}"
    echo "${blue}NETWORK(S) FINISHED!${reset}"
    echo "${blue}#######################${reset}"
    echo
}

# VOLUMES #
func_only_volumes() {
    volumes=$(docker volume ls --format '{{.Name}}')

    if [ -z "$volumes" ]; then
        echo "Volumes has no data."
    fi

    for volume in $volumes; do
        if [[ " ${IGNORED_VOLUMES_NAMES[@]} " =~ " $volume " ]]; then
            echo "Ignoring volume: $volume"
        else
            echo "Deleting volume: $volume"
            docker volume rm "$volume"
        fi
    done

    echo
    echo "${blue}#######################${reset}"
    echo "${blue}VOLUME(S) FINISHED!${reset}"
    echo "${blue}#######################${reset}"
    echo
}

###### EXECUTION ######
#################################
for param in "$@"; do
    if [ "$param" == "alldata" ]; then
        func_only_containers
        func_only_images
        func_only_networks
        func_only_volumes
    else
        case "$param" in
            onlycontainers)
                func_only_containers
                ;;
            onlyimages)
                func_only_images
                ;;
            onlynetworks)
                func_only_networks
                ;;
            onlyvolumes)
                func_only_volumes
                ;;
        esac
    fi
done