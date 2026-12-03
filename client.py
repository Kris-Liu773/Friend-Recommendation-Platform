import requests
from configparser import ConfigParser

configur = ConfigParser()
configur.read("client-config.ini")
url = configur.get("client", "webservice").rstrip("/")

def attempt(adder, method="GET", body=None):
    actURL = url + "/" + adder
    try:
        response = requests.request(method, actURL, json=body, timeout=60)
        print(f"Status Code: {response.status_code}")
        print(response.json())
    except Exception as e:
        print(e)

while True:
    print("0. Exit")
    print("1. Ping")
    print("2. Get Users")
    print("3. Create User")
    print("4. Create Friendship")
    print("5. Get Friend Recommendation")
    print("6. Create Activity")
    print("7. Get Activity")
    print("8. Get Next Invitation")
    print("9. Accept/Reject Invitation")
    print("10. Train Model")
    print("11. Assign User to Cluster")
    print("12. List Models")
    print("13. Get Model")
    print()

    choice = input("Enter choice number: ")

    try:
        if choice == "0":
            break
        elif choice == "1":
            attempt("ping")
        elif choice == "2":
            attempt("users")
        elif choice == "3":
            username = input("Username: ")
            location = input("Location: ")
            gender = input("Gender: ")
            interestsInput = input("Interests using a list of commas: ")

            interests = []
            for i in interestsInput.split(","):
                if i.strip():
                    interests.append(i.strip())
            
            same_location = input("Same location only (y/n): ")

            body = {
                "username": username,
                "location": location,
                "gender": gender or None,
                "interests": interests,
                "preferences": {
                    "same_location_only": same_location.lower() == "y"
                }
            }

            attempt("users", "POST", body)
        
        elif choice == "4":
                user_id = int(input("User ID: "))
                friend_id = int(input("Friend ID: "))

                body = {
                    "user_id": user_id,
                    "friend_id": friend_id
                }

                attempt("friendships", "POST", body)

        elif choice == "5":
            user_id = int(input("User ID: "))
            limit = int(input("Recommendation limit or 5 if not specified") or 5)

            attempt(f"users/{user_id}/recommendations?limit={limit}")
        
        elif choice == "6":
            organizer_id = int(input("Organizer ID: "))
            title = input("Activity title: ")
            interest_code = input("Interest: ")
            location = input("Location: ")
            capacity = int(input("Capacity: "))

            body = {
                "organizer_id": organizer_id,
                "title": title,
                "interest_code": interest_code,
                "location": location,
                "capacity": capacity
            }

            attempt("activities", "POST", body)
        
        elif choice == "7":
            activity_id = int(input("Activity ID: "))
            attempt(f"activities/{activity_id}")
        
        elif choice == "8":
            activity_id = int(input("Activity ID: "))
            attempt(f"activities/{activity_id}/invitations/next", "POST", {})
        
        elif choice == "9":
            activity_id = int(input("Activity ID: "))
            user_id = int(input("User ID: "))
            status = input("Status (accepted/rejected): ")

            body = {
                "status": status
            }

            attempt(f"activities/{activity_id}/invitations/{user_id}", "PUT", body)

        elif choice == "10":
            k = int(input("Number of clusters: "))
            seed = int(input("Seed or 42 if not specified: ") or 42)

            body = {
                "k": k,
                "seed": seed
            }

            attempt("clusters/train", "POST", body)

        elif choice == "11":
            user_id = int(input("User ID: "))
            model_version = input("Model version: ") 
            body = {
                "model_version": model_version
            }

            attempt(f"users/{user_id}/cluster-assignment", "POST", body)

        elif choice == "12":
            attempt("models")

        elif choice == "13":
            model_version = input("Model version: ") 
            attempt(f"models/{model_version}")
        
        else:
            print("Invalid option")
        
    except ValueError:
        print("Input choice again")

print("Exit")