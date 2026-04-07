import uuid
from datetime import datetime
import random
from pymongo import MongoClient
import bcrypt
from bson import ObjectId

# Connect to MongoDB
client = MongoClient("mongodb://localhost:27017/")  # Your MongoDB connection
db = client.matchup  # Link to the matchup database
users = db.users     # Users Collection
teams = db.teams     # Teams Collection

# Function to create teams using existing user IDs
def make_teams(num_teams=5):
    # Fetch all user IDs from the users collection
    users_cursor = users.find({}, {"_id": 1})
    user_ids = [user["_id"] for user in users_cursor]

    if len(user_ids) < 2:
        print("Not enough users to create teams.")
        return

    teams_list = []

    for _ in range(num_teams):
        # Select a random manager
        manager_id = random.choice(user_ids)

        # Exclude manager from player selection
        remaining_users = [uid for uid in user_ids if uid != manager_id]

        if len(remaining_users) < 3:
            print("Not enough players to form a team.")
            continue

        # Select between 3-10 random players
        num_players = random.randint(3, min(len(remaining_users), 10))
        players = random.sample(remaining_users, num_players)

        team = {
            "_id": ObjectId(),  # Unique ObjectId for Team
            "team_name": f"Team-{uuid.uuid4().hex[:6]}",
            "manager_id": manager_id,
            "players": players,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
        }

        teams_list.append(team)

    # Insert into MongoDB
    if teams_list:
        result = teams.insert_many(teams_list)
        print(f"{len(result.inserted_ids)} teams have been created and inserted into MongoDB.")
    else:
        print("No teams were created.")

if __name__ == "__main__":
    make_teams()
    print("Teams have been created successfully.")
