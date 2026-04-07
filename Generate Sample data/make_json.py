import uuid
from datetime import datetime
import random
from pymongo import MongoClient
import bcrypt
from bson import ObjectId

# MongoDB Connection
client = MongoClient("mongodb://localhost:27017/")
db = client.matchup
users = db.users
teams = db.teams
conversations = db.conversations
matches = db.matches

# USER LIST
user_list = [
    {"name": "admin", "username": "admin", "password": b"password", "email": "admin@matchup.com", "admin": True},
    {"name": "Jakob Caskey", "username": "jcaskey", "password": b"password31", "email": "jakobcallum@hotmail.com", "admin": False},
    {"name": "Sarah O'Neill", "username": "sarahoneill", "password": b"securePass123", "email": "sarahoneill@email.com", "admin": False},
    {"name": "Michael Johnson", "username": "mjohnson", "password": b"mj1234password", "email": "michael.johnson@gmail.com", "admin": False},
    {"name": "Emily Davis", "username": "emilydavis", "password": b"emily@1234", "email": "emily.davis@mail.com", "admin": False},
    {"name": "David Smith", "username": "davidsmith", "password": b"password987", "email": "david.smith@hotmail.com", "admin": False},
    {"name": "Olivia Thompson", "username": "oliviat", "password": b"Olivia!123", "email": "olivia.thompson@outlook.com", "admin": False},
    {"name": "James Lee", "username": "jameslee", "password": b"james!2025", "email": "james.lee@live.com", "admin": False},
    {"name": "Grace Miller", "username": "gracemiller", "password": b"grace789", "email": "grace.miller@mail.com", "admin": False},
    {"name": "Chris Martin", "username": "chrismartin", "password": b"chris@2023", "email": "chris.martin@ymail.com", "admin": False},
]

stadiums = [
    "Windsor Park",
    "The Oval Grounds",
    "Shamrock Park",
    "The Showgrounds",
    "Seaview",
    "Solitude",
    "Mourneview Park",
    "Inver Park",
    "The Oval",
    "Casement Park"
]

# Step 1: Generate Users
def generate_users():
    users.delete_many({})  # Clear existing users
    for new_user in user_list:
        new_user["password"] = bcrypt.hashpw(new_user["password"], bcrypt.gensalt())
        new_user["created_at"] = datetime.now().isoformat()
        user_id = users.insert_one(new_user).inserted_id
        print(f"User {new_user['username']} inserted with ID: {user_id}")

# Step 2: Create Teams
def make_teams(num_teams=3):
    teams.delete_many({})  # Clear teams
    users_cursor = users.find({}, {"_id": 1})
    user_ids = [user["_id"] for user in users_cursor]

    if len(user_ids) < 2:
        print("Not enough users to create teams.")
        return

    teams_list = []
    team_name_mapping = {}

    for _ in range(num_teams):
        manager_id = random.choice(user_ids)
        remaining_users = [uid for uid in user_ids if uid != manager_id]
        num_players = random.randint(3, min(5, len(remaining_users)))
        players = random.sample(remaining_users, num_players)

        team_name = f"Team-{uuid.uuid4().hex[:6]}"  # Unique team name
        team = {
            "_id": ObjectId(),
            "team_name": team_name,
            "manager_id": manager_id,
            "players": players,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
        }
        teams_list.append(team)
        team_name_mapping[team["_id"]] = team_name  # Store mapping of team_id to team_name

        # Update Users with team_id
        users.update_one({"_id": manager_id}, {"$set": {"team_id": team["_id"]}})
        users.update_many({"_id": {"$in": players}}, {"$set": {"team_id": team["_id"]}})

    teams.insert_many(teams_list)
    print(f"{len(teams_list)} teams created and linked to users.")

    return team_name_mapping  # Return the mapping for later use


# Function to create matches
def create_matches(num_matches=10):
    team_name_mapping = make_teams()  # Get the mapping of team ids to names
    teams_cursor = teams.find({}, {"_id": 1})
    team_ids = [team["_id"] for team in teams_cursor]

    if len(team_ids) < 1:
        print("Not enough teams to create matches.")
        return

    matches_list = []

    for _ in range(num_matches):
        team1_id = random.choice(team_ids)
        status = "open"
        match_date = datetime.now().strftime("%d/%m/%Y")
        match_time = f"{random.randint(18, 20)}:{random.choice([0, 15, 30, 45]):02d}"
        location = random.choice(stadiums)
        created_at = updated_at = datetime.now().isoformat()

        match = {
            "_id": ObjectId(),
            "team1_id": team1_id,
            "team2_id": None,  # No team assigned yet
            "status": status,
            "match_date": match_date,
            "match_time": match_time,
            "location": location,
            "created_at": created_at,
            "updated_at": updated_at,
            "team1_name": team_name_mapping[team1_id],  # Store team1 name
            "team2_name": None,  # No team assigned yet
        }
        matches_list.append(match)

    matches.insert_many(matches_list)
    print(f"{len(matches_list)} matches created successfully, waiting for teams to join.")

# Step 4: Generate Random Conversations
def generate_random_conversations(num_conversations=10):
    conversations.delete_many({})  # Clear conversations
    message_texts = [
        "Hey, what's up?",
        "Are we still on for the match?",
        "What time is the game?",
        "Can we reschedule?",
        "Let's play again soon!",
        "Great game last time!",
        "I'm looking forward to the match!"
    ]

    user_ids = [str(user["_id"]) for user in users.find({}, {"_id": 1})]

    conversations_list = []

    for _ in range(num_conversations):
        p1, p2 = random.sample(user_ids, 2)
        messages = [
            {
                "sender_id": random.choice([p1, p2]),
                "message_text": random.choice(message_texts),
                "sent_at": datetime.now().isoformat()
            }
            for _ in range(random.randint(2, 5))
        ]

        conversation = {
            "conversation_name": f"Conversation-{uuid.uuid4().hex[:6]}",  # Add conversation name
            "participants": [p1, p2],
            "messages": messages,
            "created_at": datetime.now().isoformat(),
            "last_updated_at": datetime.now().isoformat()
        }
        conversations_list.append(conversation)

    conversations.insert_many(conversations_list)
    print(f"{num_conversations} conversations generated.")

if __name__ == "__main__":
    print("🚀 System Setup Starting...\n")
    generate_users()
    make_teams()
    create_matches()  # Create matches using current team ids
    generate_random_conversations()
    print("\n✅ All users, teams, matches, and conversations have been generated successfully!")
