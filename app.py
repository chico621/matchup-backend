from flask import Flask, make_response, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime, timedelta
from flask_cors import CORS
import uuid
import jwt
import bcrypt
from pymongo import MongoClient
from bson import ObjectId
from functools import wraps

app = Flask(__name__)
CORS(app)
app.config['SECRET_KEY']='mysecret'

client = MongoClient("mongodb://127.0.0.1:27017")
db = client.matchup
matches = db.matches
conversations = db.conversations
users = db.users
teams = db.teams
blacklist = db.blacklist

def jwt_required(func):
    @wraps(func)
    def jwt_required_wrapper(*args, **kwargs):
        token = None
        if 'x-access-token' in request.headers:
            token = request.headers['x-access-token']
        if not token:
            return make_response(jsonify({'message': 'Token is missing'}), 401)
        try:
            data = jwt.decode(token, app.config['SECRET_KEY'], algorithms="HS256")
        except:
            return make_response(jsonify({'message': 'Token is invalid'}), 401)
        bl_token = blacklist.find_one({"token":token})
        if bl_token is not None:
            return make_response(jsonify( {'message' : 'Token has been cancelled' } ), 401)
        return func(*args, **kwargs)
    return jwt_required_wrapper

def admin_required(func):
    @wraps(func)
    def admin_required_wrapper(*args, **kwargs):
        token = request.headers['x-access-token']
        data = jwt.decode(
            token, app.config['SECRET_KEY'], algorithms="HS256")
        if data["admin"]:
            return func(*args, **kwargs)
        else:
            return make_response(jsonify( {'message' : 'Admin access required' } ), 401 )
    return admin_required_wrapper

@app.route('/api/v1.0/logout', methods=["GET"])
@jwt_required
def logout():
    token = request.headers['x-access-token'] # Get JWT token and add it to blacklist
    blacklist.insert_one({"token":token})
    return make_response(jsonify( {'message' : 'Logout successful' } ), 200 )


@app.route('/api/v1.0/login', methods=["GET"])
def login():
    auth = request.authorization
    if auth:
        user = users.find_one({'username': auth.username})
        if user is not None:
            if bcrypt.checkpw(bytes(auth.password, 'UTF-8'), user["password"]):
                token = jwt.encode({
                    'user': auth.username,
                    'admin' : user['admin'],
                    'exp': datetime.utcnow() + timedelta(hours=1)
                }, app.config['SECRET_KEY'], algorithm="HS256")
                
                # Create the user_info dictionary and add team_id only if it exists
                user_info = {
                    "_id": str(user["_id"]),
                    "username": user['username'],
                    "email": user['email'],
                    "name" : user['name'],
                    "admin": user['admin']
                }

                # Add team_id only if it exists
                if 'team_id' in user:
                    user_info["team_id"] = str(user['team_id'])

                return make_response(jsonify({'token': token, 'user': user_info}), 200)
            else:
                return make_response(jsonify({'message': 'Bad password'}), 401)
        else:
            return make_response(jsonify({'message': 'Bad username'}), 401)
    return make_response(jsonify({'message': 'Authentication required'}), 401)

    
    return make_response(jsonify(data_to_return), 200) # Return List

@app.route("/api/v1.0/signup", methods=["POST"])
def add_user():
    if "username" in request.form and "email" in request.form and "password" in request.form and "name" in request.form:
        # Hash the password using bcrypt
        hashed_password = bcrypt.hashpw(request.form["password"].encode('utf-8'), bcrypt.gensalt())

        # Create the new user object
        new_user = {
            "_id": ObjectId(),
            "username": request.form["username"],
            "name": request.form["name"],
            "email": request.form["email"],
            "password": hashed_password,  # Store the hashed password as a string
            "admin": False,  # Default to non-admin
            "team_id": None,  # Default to no team
        }

        # Insert the new user into the database
        new_user_id = users.insert_one(new_user)

        # Generate the URL for the new user
        new_user_link = f"http://localhost:5000/api/v1.0/users/{new_user_id.inserted_id}"

        # Return a response with the new user URL
        return make_response(jsonify({"url": new_user_link}), 201)

    # Return an error if required form data is missing
    return make_response(jsonify({"error": "Missing form data"}), 404)



@app.route("/api/v1.0/users", methods=["GET"])
def show_all_users():
    page_num, page_size = 1, 500
    if request.args.get('pn'):
        page_num = int(request.args.get('pn'))
    if request.args.get('ps'):
        page_size = int(request.args.get('ps'))
    
    page_start = (page_size * (page_num - 1))
    
    data_to_return = []
    for user in users.find({}, {'password': 0}).skip(page_start).limit(page_size):
        user['_id'] = str(user['_id'])  # Convert _id to string

        if 'team_id' in user:  # Check if 'team_id' exists
            user['team_id'] = str(user['team_id'])  # Convert team_id to string

        data_to_return.append(user)  # Append user to list

    return make_response(jsonify(data_to_return), 200)



@app.route("/api/v1.0/users/<string:id>", methods=["GET"])
def show_one_user(id):
    user = users.find_one({'_id':ObjectId(id)}, {'password':0})
    if user is not None: # Checks user is not empty
        user['_id'] = str(user['_id']) # Convert to string

        if 'team_id' in user:  # Check if 'team_id' exists
            user['team_id'] = str(user['team_id'])  # Convert team_id to string
        
        return make_response( jsonify( user ), 200 )
    else:
       return make_response( jsonify({"error" : "Invalid User ID"} ), 404 ) # Error Handling


@app.route("/api/v1.0/conversations/<string:user_id>", methods=["GET"])
def get_user_conversations(user_id):
    if not user_id:
        return jsonify({"error": "User ID is required"}), 400

    # Find conversations where the user is a participant
    conversation_cursor = conversations.find({
        "participants": user_id
    })

    conversation_list = []
    for convo in conversation_cursor:
        conversation_data = {
            "conversation_id": str(convo.get("_id", "")),
            "conversation_name": convo.get("conversation_name", ""),
            "participants": convo.get("participants", []),
            "created_at": convo.get("created_at", ""),
            "last_updated_at": convo.get("last_updated_at", ""),
            "messages": []
        }

        if "messages" in convo:
            conversation_data["messages"] = [{
                "sender_id": msg.get("sender_id", ""),
                "message_text": msg.get("message_text", ""),
                "sent_at": msg.get("sent_at", "")
            } for msg in convo["messages"]]

        conversation_list.append(conversation_data)

    if conversation_list:
        return jsonify(conversation_list), 200
    else:
        # Return an empty array instead of 404 if no conversations are found
        return jsonify([]), 200



@app.route("/api/v1.0/viewconversation/<string:id>", methods=["GET"])
def show_one_conversation(id):
    conversation = conversations.find_one({"_id": ObjectId(id)})

    if conversation:
        conversation['_id'] = str(conversation['_id'])
        
        for msg in conversation.get('messages', []):
            if '_id' in msg:
                msg['_id'] = str(msg['_id'])

        return make_response(jsonify(conversation), 200)
    else:
        return make_response(jsonify({"error": "Invalid conversation ID"}), 404)

@app.route('/api/v1.0/sendmessage/<conversation_id>', methods=['POST'])
def send_message(conversation_id):
    data = request.json
    sender_id = data.get("sender_id")
    message_text = data.get("message_text")

    if not sender_id or not message_text:
        return jsonify({"error": "Missing sender_id or message_text"}), 400

    # Ensure conversation_id is an ObjectId
    try:
        conversation_id = ObjectId(conversation_id)
    except:
        return jsonify({"error": "Invalid conversation ID"}), 400

    message = {
        "sender_id": sender_id,
        "message_text": message_text,
        "sent_at": datetime.utcnow().isoformat()
    }

    # Update conversation by appending the message
    result = db.conversations.update_one(
        {"_id": conversation_id},
        {"$push": {"messages": message}}
    )

    if result.modified_count == 0:
        return jsonify({"error": "Conversation not found or not updated"}), 404

    return jsonify({"success": True, "message": "Message sent successfully"}), 200

@app.route('/api/v1.0/conversations', methods=['POST'])
def create_conversation():
    data = request.json
    participants = data.get("participants")
    conversation_name = data.get("conversation_name")  # Get conversation name from the request

    if not participants or len(participants) < 2:
        return jsonify({"error": "At least two participants are required"}), 400

    if not conversation_name:
        return jsonify({"error": "Conversation name is required"}), 400

    # Check if conversation exists
    existing_conversation = db.conversations.find_one({
        "participants": {"$all": participants}
    })

    if existing_conversation:
        return jsonify({"message": "Conversation already exists", "conversation_id": str(existing_conversation["_id"])}), 200

    # Create new conversation with the provided name
    new_conversation = {
        "participants": participants,
        "conversation_name": conversation_name,  # Store the conversation name
        "messages": [],
        "created_at": datetime.now(),
        "last_updated_at": datetime.now()
    }

    inserted = db.conversations.insert_one(new_conversation)
    return jsonify({"message": "Conversation created", "conversation_id": str(inserted.inserted_id)}), 201


@app.route("/api/v1.0/conversations/<string:id>", methods=["DELETE"])
def delete_conversation(id):
    result = conversations.delete_one( { "_id" : ObjectId(id) } )
    if result.deleted_count == 1:
        return make_response( jsonify( {} ), 204)
    else:
        return make_response( jsonify({ "error" : "Invalid conversation ID" } ), 404)

@app.route("/api/v1.0/teams", methods=["GET"])
def show_all_teams():
    page_num, page_size = 1, 50
    if request.args.get('pn'):
        page_num = int(request.args.get('pn'))
    if request.args.get('ps'):
        page_size = int(request.args.get('ps'))
    page_start = (page_size * (page_num - 1))

    data_to_return = []

    def convert_objectid(team):
        team['_id'] = str(team['_id'])  # Convert _id to string
        team['manager_id'] = str(team['manager_id'])  # Convert manager_id to string
        team['players'] = [str(player) for player in team['players']]  # Convert player ObjectIds to strings
        return team

    for team in teams.find().skip(page_start).limit(page_size):
        data_to_return.append(convert_objectid(team))

    return make_response(jsonify(data_to_return), 200)

@jwt_required
@app.route("/api/v1.0/teams/<string:id>", methods=["GET"])
def show_one_team(id):
    team = teams.find_one({'_id':ObjectId(id)})
    if team is not None:
        team['_id'] = str(team['_id'])
        team['manager_id'] = str(team['manager_id'])  # Convert manager_id to string
        team['players'] = [str(player) for player in team['players']]
        return make_response( jsonify( team ), 200 )
    else:
        return make_response( jsonify({"error" : "Invalid match ID"} ), 404 )

@app.route("/api/v1.0/teams", methods=["POST"])
@jwt_required  # Ensure the user is logged in
def create_team():
    if "team_name" in request.form and \
        "user_id" in request.form:
        new_team = {
            "team_name": request.form["team_name"],  # Get team name from the form
            "manager_id": request.form["user_id"],  # Set manager_id to the current logged-in user's ID
            "players": [],                            # Set players to an empty array
            "created_at": datetime.now(),
            "updated_at": datetime.now(),
        }

        new_team_id = teams.insert_one(new_team)
        new_team_link = "http://localhost:5000/api/v1.0/teams/" + str(new_team_id.inserted_id)
        return make_response(jsonify({"url": new_team_link}), 201)
    
    else:
        return make_response(jsonify({"error": "Missing form data"}), 404)       

@app.route("/api/v1.0/matches", methods=["GET"])
def show_all_matches():
    page_num, page_size = 1, 50
    if request.args.get('pn'):
        page_num = int(request.args.get('pn'))
    if request.args.get('ps'):
        page_size = int(request.args.get('ps'))
    page_start = (page_size * (page_num - 1))

    data_to_return = []
    for match in matches.find().skip(page_start).limit(page_size):
        match['_id'] = str(match['_id'])
        match['team1_id'] = str(match['team1_id'])
        match['team2_id'] = str(match['team2_id'])

        data_to_return.append(match)
        
    return make_response( jsonify(data_to_return), 200 )

@app.route("/api/v1.0/matches/<string:id>", methods=["GET"])
def show_one_match(id):
    match = matches.find_one({'_id':ObjectId(id)})
    if match is not None:
        match['_id'] = str(match['_id'])
        match['team1_id'] = str(match['team1_id'])
        match['team2_id'] = str(match['team2_id'])
        return make_response( jsonify( match ), 200 )
    else:
        return make_response( jsonify({"error" : "Invalid match ID"} ), 404 )
    
@app.route("/api/v1.0/matches", methods=["POST"])
def add_match():
    if "date" in request.form and \
        "time" in request.form and \
        "location" in request.form and \
        "team1_id" in request.form:

        team1_id = request.form.get("team1_id")
        
        team1 = teams.find_one({"_id": ObjectId(team1_id)})
        if not team1:
            return make_response(jsonify({"error": "Team not found"}), 404)

        team1_name = team1.get("team_name", "Unknown Team")

        new_match = {
            "team1_id": team1_id,
            "team2_id": None,
            "status": "open",
            "match_date": request.form["date"],
            "match_time": request.form["time"],
            "location": request.form["location"],
            "created_at": datetime.now(),
            "updated_at": datetime.now(),
            "team1_name": team1_name,
        }

        # Insert the new match into the MongoDB collection
        new_match_id = matches.insert_one(new_match)
        new_match_link = "http://localhost:5000/api/v1.0/matches/" + str(new_match_id.inserted_id)
        
        # Return the URL of the new match
        return make_response(jsonify({"url": new_match_link}), 201)
    else:
        return make_response(jsonify({"error": "Missing form data"}), 404)

@jwt_required
@app.route("/api/v1.0/matches/<string:id>/edit", methods=["PUT"])
def edit_match(id):
    if "date" in request.form and "time" in request.form and "location" in request.form:
        result = matches.update_one(
            { "_id" : ObjectId(id) },
            {
                "$set" : { 
                    "match_date" : request.form["date"],
                    "match_time" : request.form["time"],
                    "location" : request.form["location"],
                    "updated_at" : datetime.now()
                }
            }
        )
        if result.matched_count == 1:
            edited_match_link = "http://localhost:5000/api/v1.0/matches/" + id
            return make_response(jsonify({ "url": edited_match_link }), 200)
        else:
            return make_response(jsonify({ "error": "Invalid match ID" }), 404)
    else:
        return make_response(jsonify({ "error" : "Missing form data" }), 404)

@app.route("/api/v1.0/teams/<string:team_id>/join", methods=["PUT"])
def join_team(team_id):
    if "user_id" not in request.json:
        return make_response(jsonify({"error": "Missing user_id in request"}), 400)

    try:
        user_id = ObjectId(request.json["user_id"])
        team_id = ObjectId(team_id)

        # Fetch user
        user = users.find_one({"_id": user_id})
        if not user:
            return make_response(jsonify({"error": "User not found"}), 404)

        # Fetch team
        team = teams.find_one({"_id": team_id})
        if not team:
            return make_response(jsonify({"error": "Invalid team ID"}), 404)

        current_team_id = user.get("team_id")

        if current_team_id and current_team_id != "No Team":
            if current_team_id == team_id:
                return make_response(jsonify({"error": "User is already in this team"}), 400)

            # Remove user from the old team
            teams.update_one(
                {"_id": current_team_id},
                {"$pull": {"players": user_id}}
            )

        # Add user to new team
        teams.update_one(
            {"_id": team_id},
            {"$addToSet": {"players": user_id}}
        )

        # Update user's team_id
        users.update_one(
            {"_id": user_id},
            {"$set": {"team_id": team_id}}
        )

        return make_response(jsonify({"message": "Successfully joined the team!"}), 200)

    except Exception as e:
        print(f"Error in join_team: {e}")
        return make_response(jsonify({"error": "Internal server error"}), 500)




@app.route("/api/v1.0/matches/<string:id>", methods=["PUT"])
def join_match(id):
    if "team_id" in request.json:
        team_id = request.json["team_id"]

        # Fetch team name from database using team_id
        team = teams.find_one({"_id": ObjectId(team_id)})
        if not team:
            return make_response(jsonify({"error": "Invalid team ID"}), 400)

        team_name = team.get("team_name", "Unknown Team")  # Ensure a fallback name

        result = matches.update_one(
            {"_id": ObjectId(id)},
            {
                "$set": {
                    "team2_id": team_id,
                    "team2_name": team_name,  # Add team2_name here
                }
            }
        )

        if result.matched_count == 1:
            edited_match_link = f"http://localhost:5000/api/v1.0/matches/{id}"
            return make_response(jsonify({"url": edited_match_link}), 200)
        else:
            return make_response(jsonify({"error": "Invalid match ID"}), 404)
    else:
        return make_response(jsonify({"error": "Missing team_id in request"}), 400)




@jwt_required
@admin_required
@app.route("/api/v1.0/matches/<string:id>", methods=["DELETE"])
def delete_match(id):
    result = matches.delete_one( { "_id" : ObjectId(id) } )
    if result.deleted_count == 1:
        return make_response( jsonify( {} ), 204)
    else:
        return make_response( jsonify({ "error" : "Invalid match ID" } ), 404)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
