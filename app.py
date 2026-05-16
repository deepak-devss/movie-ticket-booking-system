from flask import Flask, request, jsonify, session, send_from_directory
from flask_cors import CORS
from pymongo import MongoClient
from bson import ObjectId
import bcrypt
import datetime
import os
import re

try:
    import razorpay
except ImportError:
    razorpay = None

# ── Razorpay Setup ────────────────────────────────────────────────────────────
RAZORPAY_KEY_ID = os.environ.get("RAZORPAY_KEY_ID")
RAZORPAY_KEY_SECRET = os.environ.get("RAZORPAY_KEY_SECRET")
razorpay_client = None
try:
    razorpay_client = razorpay.Client(auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET))
except Exception as e:
    print(f"⚠️ Razorpay Client Init Failed: {e}")

# ── App Setup ─────────────────────────────────────────────────────────────────
app = Flask(__name__, static_folder="static", static_url_path="")
app.secret_key = os.environ.get("SECRET_KEY")
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"]   = False
app.config["SESSION_COOKIE_HTTPONLY"] = True

CORS(app,
     supports_credentials=True,
     origins=["http://localhost:5000", "http://127.0.0.1:5000"])

# ── MongoDB ───────────────────────────────────────────────────────────────────
MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/")
try:
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    client.server_info()
    print("✅ Connected to MongoDB")
except Exception as e:
    print(f"❌ MongoDB connection failed: {e}")
    raise SystemExit(1)

db           = client["movie_booking"]
users_col    = db["users"]
movies_col   = db["movies"]
shows_col    = db["shows"]
bookings_col = db["bookings"]

# ── Serializer ────────────────────────────────────────────────────────────────
def serialize(obj):
    if isinstance(obj, list):
        return [serialize(i) for i in obj]
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if isinstance(v, ObjectId):
                out[k] = str(v)
            elif isinstance(v, datetime.datetime):
                out[k] = v.isoformat()
            elif isinstance(v, bytes):
                out[k] = None   # never expose password hash
            elif isinstance(v, (dict, list)):
                out[k] = serialize(v)
            else:
                out[k] = v
        return out
    return obj

# ── Auth helpers ──────────────────────────────────────────────────────────────
def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    try:
        return users_col.find_one({"_id": ObjectId(uid)})
    except Exception:
        return None

def require_login(f):
    from functools import wraps
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user():
            return jsonify({"error": "Login required"}), 401
        return f(*args, **kwargs)
    return wrapper

# ── Seed ──────────────────────────────────────────────────────────────────────

def seed_db():
    print("🌱 Clearing and Reseeding database…")
    movies_col.drop()
    shows_col.drop()
    movies = [
        {"title":"KGF: Chapter 2","genre":["Action","Crime"],"duration":168,"rating":"UA 16+",
         "description":"Rocky embarks on a quest to become the richest man in the world.","language":"Kannada",
         "poster":"photos/kgf2.jpg","release_date":"2022-04-14",
         "cast":["Yash", "Srinidhi Shetty", "Sanjay Dutt"]},
        {"title":"Ponniyin Selvan: I","genre":["Historical","Drama"],"duration":167,"rating":"UA 13+",
         "description":"The story of Arulmozhivarman, a prince in the Chola dynasty.","language":"Tamil",
         "poster":"photos/ps2.jpg","release_date":"2022-09-30",
         "cast":["Vikram", "Aishwarya Rai", "Jayam Ravi", "Karthi"]},
        {"title":"Dunki","genre":["Comedy","Drama"],"duration":161,"rating":"UA 13+",
         "description":"A story of friends smuggling themselves into the UK.","language":"Hindi",
         "poster":"photos/dunki.jpg","release_date":"2023-12-21",
         "cast":["Shah Rukh Khan", "Taapsee Pannu", "Vicky Kaushal"]},
        {"title":"LIK","genre":["Romance","Sci-Fi"],"duration":150,"rating":"UA 13+",
         "description":"A Love story takes place in 2040.","language":"Tamil",
         "poster":"photos/lik.jpg","release_date":"2024-01-15",
         "cast":["Pradeep Ranganathan", "SJ Suryah", "Krithi Shetty"]},
        {"title":"MR.X","genre":["Mystery","Thriller"],"duration":140,"rating":"UA 13+",
         "description":"A mysterious detective solves impossible cases.","language":"Tamil",
         "poster":"photos/mrx.jpg","release_date":"2024-02-20",
         "cast":["Arya", "Manju Warrier"]},
        {"title":"Leader","genre":["Thriller"],"duration":155,"rating":"UA 13+",
         "description":"The rise of a political leader.","language":"Tamil",
         "poster":"photos/leader.jpg","release_date":"2024-03-10",
         "cast":["Legend Saravanan", "Shaam", "Andrea Jeremiah"]},
        {"title":"TN 2026","genre":["Political","Drama"],"duration":160,"rating":"UA 16+",
         "description":"A futuristic political drama set in Tamil Nadu.","language":"Tamil",
         "poster":"photos/tn2026.jpg","release_date":"2024-04-05",
         "cast":["Natty Subramaiam", "Thambi Ramaiah"]},
        {"title":"Dacoit","genre":["Crime","Drama"],"duration":145,"rating":"UA 13+",
         "description":"A story of bandits and justice.","language":"Hindi",
         "poster":"photos/dacoit.jpg","release_date":"2024-05-12",
         "cast":["Adivi Sesh", "Mrunal Thakur"]},
        {"title":"Youth","genre":["Drama","Romance"],"duration":130,"rating":"UA 13+",
         "description":"A coming-of-age story.","language":"Tamil",
         "poster":"photos/youth.jpg","release_date":"2024-06-18",
         "cast":["Ken Karunas", "Anishma Anilkumar", "Suraj Venjaramoodu"]},
        {"title":"With Love","genre":["Romance","Comedy"],"duration":125,"rating":"UA 13+",
         "description":"A romantic comedy.","language":"Tamil",
         "poster":"photos/withlove.jpg","release_date":"2024-07-25",
         "cast":["Abishan Jeevinth", "Anaswara Rajan"]},
        {"title":"Dhurandar The Revenge","genre":["Action","Fantasy"],"duration":230,"rating":"A",
         "description":"A revenge saga from a spy.","language":"Hindi",
         "poster":"photos/dhurandar2.jpg","release_date":"2024-08-30",
         "cast":["Ranveer Singh", "R. Madhavan", "Sanjay Dutt", ""]},
        {"title":"Project Hail Mary","genre":["Sci-Fi","Adventure"],"duration":180,"rating":"UA 13+",
         "description":"A lone astronaut's mission to save Earth.","language":"English",
         "poster":"https://images.unsplash.com/photo-1464802686167-b939a6910659?w=400&q=80","release_date":"2024-09-15",
         "cast":["Ryan Gosling", "Sandra Bullock", "Jake Johnson"]},
    ]
    ids    = movies_col.insert_many(movies).inserted_ids
    times  = ["10:00 AM","1:30 PM","5:00 PM","8:30 PM"]
    screens= ["PVR Cinemas","INOX","Rohini","Sathyam","Vetri"]
    prices = {"Classic":100,"Standard":220}
    today  = datetime.date.today()
    docs   = []
    for mid in ids:
        for d in range(7):
            show_date = today + datetime.timedelta(days=d)
            for screen in screens:
                if screen == "PVR Cinemas":
                    seats_per_row = 20
                    prices = {"Classic":100,"Standard":250}
                elif screen == "INOX":
                    seats_per_row = 30
                    prices = {"Standard":500}
                else:  # Rohini, Sathyam, Vetri
                    seats_per_row = 25
                    prices = {"Classic":100,"Standard":220}
                base_seats  = []
                for r in ["A","B","C","D","E","F","G","H","I","J"]:
                    for n in range(1, seats_per_row + 1):
                        if screen == "INOX":
                            st = "Standard"
                        else:
                            st = "Classic" if r in ["A","B","C"] else "Standard"
                        base_seats.append({"id":f"{r}{n}","row":r,"number":n,"type":st,"price":prices[st],"booked":False})
                
                for t in times:
                    seats_copy = [dict(s) for s in base_seats]
                    docs.append({"movie_id":mid,"screen":screen,"date":str(show_date),"time":t,"seats":seats_copy,"prices":prices})
    shows_col.insert_many(docs)
    print(f"✅ Seeded {len(movies)} movies and {len(docs)} shows.")

if movies_col.count_documents({}) == 0:
    seed_db()

# ── Auth routes ───────────────────────────────────────────────────────────────
def validate_password(password):
    if len(password) < 8:
        return False, "Password must be at least 8 characters long"
    if not re.search(r'[A-Z]', password):
        return False, "Password must contain at least one uppercase letter"
    if not re.search(r'[a-z]', password):
        return False, "Password must contain at least one lowercase letter"
    if not re.search(r'\d', password):
        return False, "Password must contain at least one number"
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        return False, "Password must contain at least one special character"
    return True, ""

@app.route("/api/register", methods=["POST"])
def register():
    data     = request.get_json(silent=True) or {}
    name     = (data.get("name")     or "").strip()
    email    = (data.get("email")    or "").strip().lower()
    password = (data.get("password") or "").strip()
    if not name or not email or not password:
        return jsonify({"error": "All fields are required"}), 400
    
    # Validate password strength
    is_valid, error_msg = validate_password(password)
    if not is_valid:
        return jsonify({"error": error_msg}), 400
    
    if users_col.find_one({"email": email}):
        return jsonify({"error": "Email already registered"}), 409
    # FIXED: store hash as decoded string so it round-trips through MongoDB cleanly
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    uid = users_col.insert_one({
        "name": name, "email": email, "password": hashed,
        "created_at": datetime.datetime.now(datetime.UTC)
    }).inserted_id
    session["user_id"] = str(uid)
    return jsonify({"message": "Registered successfully", "name": name}), 201

@app.route("/api/login", methods=["POST"])
def login():
    data     = request.get_json(silent=True) or {}
    email    = (data.get("email")    or "").strip().lower()
    password = (data.get("password") or "").strip()
    user = users_col.find_one({"email": email})
    if not user:
        return jsonify({"error": "Invalid email or password"}), 401
    stored = user["password"]
    if isinstance(stored, str):
        stored = stored.encode("utf-8")   # handle both old bytes and new string
    if not bcrypt.checkpw(password.encode("utf-8"), stored):
        return jsonify({"error": "Invalid email or password"}), 401
    session["user_id"] = str(user["_id"])
    return jsonify({"message": "Login successful", "name": user["name"]}), 200

@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Logged out"}), 200

@app.route("/api/me", methods=["GET"])
def me():
    user = current_user()
    if not user:
        return jsonify({"logged_in": False}), 200
    return jsonify({"logged_in": True, "name": user["name"], "email": user["email"]}), 200

# ── Movie routes ──────────────────────────────────────────────────────────────
@app.route("/api/movies", methods=["GET"])
def get_movies():
    query  = {}
    genre  = request.args.get("genre","").strip()
    search = request.args.get("search","").strip()
    if genre:  query["genre"]  = genre
    if search: query["title"]  = {"$regex": search, "$options": "i"}
    return jsonify(serialize(list(movies_col.find(query)))), 200

@app.route("/api/movies/<movie_id>", methods=["GET"])
def get_movie(movie_id):
    try:
        movie = movies_col.find_one({"_id": ObjectId(movie_id)})
    except Exception:
        return jsonify({"error": "Invalid ID"}), 400
    if not movie:
        return jsonify({"error": "Not found"}), 404
    return jsonify(serialize(movie)), 200

# ── Show routes ───────────────────────────────────────────────────────────────
@app.route("/api/shows", methods=["GET"])
def get_shows():
    movie_id = request.args.get("movie_id","").strip()
    if not movie_id:
        return jsonify({"error": "movie_id required"}), 400
    try:
        query = {"movie_id": ObjectId(movie_id)}
    except Exception:
        return jsonify({"error": "Invalid movie_id"}), 400
    date = request.args.get("date")
    if date: query["date"] = date
    shows = list(shows_col.find(query))
    for show in shows:
        total_seats = len(show["seats"])
        booked_seats = sum(1 for s in show["seats"] if s["booked"])
        show["available"] = total_seats - booked_seats
    return jsonify(serialize(shows)), 200

@app.route("/api/shows/<show_id>/seats", methods=["GET"])
def get_seats(show_id):
    try:
        show = shows_col.find_one({"_id": ObjectId(show_id)})
    except Exception:
        return jsonify({"error": "Invalid ID"}), 400
    if not show:
        return jsonify({"error": "Not found"}), 404
    return jsonify(serialize(show)), 200

# ONLY showing UPDATED PARTS — rest remains SAME

# ── Booking routes ────────────────────────────────────────────────────────────
@app.route("/api/bookings", methods=["POST"])
@require_login
def create_booking():
    data    = request.get_json(silent=True) or {}
    show_id = data.get("show_id","")
    seats   = data.get("seats", [])
    snacks_price = data.get("snacks_price", 0)
    discount = data.get("discount", 0)

    if not show_id or not seats:
        return jsonify({"error": "show_id and seats required"}), 400

    try:
        show = shows_col.find_one({"_id": ObjectId(show_id)})
    except:
        return jsonify({"error": "Invalid show_id"}), 400

    if not show:
        return jsonify({"error": "Show not found"}), 404

    # 🚫 DO NOT LOCK SEATS HERE
    seat_map = {s["id"]: s for s in show["seats"]}
    total = 0

    for sid in seats:
        s = seat_map.get(sid)
        if not s:
            return jsonify({"error": f"Seat {sid} not found"}), 400
        total += s["price"]

    total += snacks_price
    total -= discount
    if total < 0:
        total = 0

    gst = round(total * 0.18, 2)
    total_with_gst = total + gst

    user = current_user()
    movie = movies_col.find_one({"_id": show["movie_id"]})

    bid = bookings_col.insert_one({
        "user_id": user["_id"],
        "user_name": user["name"],
        "user_email": user["email"],
        "show_id": ObjectId(show_id),
        "movie_id": show["movie_id"],
        "movie_title": movie["title"] if movie else "Unknown",
        "show_date": show["date"],
        "show_time": show["time"],
        "screen": show["screen"],
        "seats": seats,   # store only IDs
        "snacks_price": snacks_price,
        "discount": discount,
        "total": total,
        "gst": gst,
        "total_with_gst": total_with_gst,
        "status": "pending",
        "created_at": datetime.datetime.now(datetime.UTC)
    }).inserted_id

    # Create Razorpay Order
    razor_order_id = None
    if razorpay_client and not RAZORPAY_KEY_ID.startswith("rzp_test_dummy"):
        try:
            order_data = {
                "amount": int(total_with_gst * 100),  # amount in paise
                "currency": "INR",
                "receipt": str(bid),
                "payment_capture": 1
            }
            order = razorpay_client.order.create(data=order_data)
            razor_order_id = order['id']
            bookings_col.update_one({"_id": bid}, {"$set": {"razorpay_order_id": razor_order_id}})
        except Exception as e:
            print(f"Razorpay Order Error: {e}")

    return jsonify({
        "message": "Proceed to payment",
        "booking_id": str(bid),
        "amount": total_with_gst,
        "total": total,
        "gst": gst,
        "total_with_gst": total_with_gst,
        "razorpay_order_id": razor_order_id,
        "razorpay_key": RAZORPAY_KEY_ID
    }), 201


# ── PAYMENT (UPDATED CORE LOGIC) ──────────────────────────────────────────────

@app.route("/api/bookings/<booking_id>/pay", methods=["POST"])
@require_login
def confirm_payment(booking_id):
    data = request.get_json(silent=True) or {}

    user = current_user()

    try:
        booking = bookings_col.find_one({
            "_id": ObjectId(booking_id),
            "user_id": user["_id"]
        })
    except:
        return jsonify({"error": "Invalid ID"}), 400

    if not booking:
        return jsonify({"error": "Booking not found"}), 404

    if booking["status"] == "confirmed":
        return jsonify({"error": "Already paid"}), 400

    if booking["status"] == "cancelled":
        return jsonify({"error": "Booking cancelled"}), 400

    # Verify Razorpay Signature (if provided and keys are real)
    payment_id = data.get("payment_id")
    order_id = data.get("order_id")
    signature = data.get("signature")
    
    if razorpay_client and not RAZORPAY_KEY_ID.startswith("rzp_test_dummy") and payment_id and order_id and signature:
        try:
            razorpay_client.utility.verify_payment_signature({
                'razorpay_order_id': order_id,
                'razorpay_payment_id': payment_id,
                'razorpay_signature': signature
            })
        except razorpay.errors.SignatureVerificationError:
            return jsonify({"error": "Payment verification failed"}), 400

    # 🎯 STEP 1: CHECK SEATS AGAIN (CRITICAL)
    show = shows_col.find_one({"_id": booking["show_id"]})
    seat_map = {s["id"]: s for s in show["seats"]}

    for sid in booking["seats"]:
        if seat_map[sid]["booked"]:
            return jsonify({
                "error": f"Seat {sid} already booked by another user"
            }), 409

    # 🎯 STEP 2: LOCK SEATS NOW
    for sid in booking["seats"]:
        shows_col.update_one(
            {"_id": booking["show_id"], "seats.id": sid},
            {"$set": {"seats.$.booked": True}}
        )

    # 🎯 STEP 3: MARK PAYMENT SUCCESS
    now = datetime.datetime.now(datetime.UTC)
    bookings_col.update_one(
        {"_id": ObjectId(booking_id)},
        {
            "$set": {
                "status": "confirmed",
                "paid_at": now,
                "payment_method": data.get("payment_method", "UPI / Card / NetBanking"),
                "payment_id": data.get("payment_id") or f"PAY{int(now.timestamp())}"
            }
        }
    )

    return jsonify({
        "message": "✅ Payment Successful",
        "booking_id": booking_id,
        "amount": booking["total_with_gst"],
        "total": booking["total"],
        "gst": booking["gst"],
        "total_with_gst": booking["total_with_gst"]
    }), 200


@app.route("/api/bookings", methods=["GET"])
@require_login
def get_user_bookings():
    user = current_user()
    return jsonify(serialize(list(bookings_col.find({"user_id": user["_id"]}).sort("booked_at",-1)))), 200

@app.route("/api/bookings/<booking_id>", methods=["DELETE"])
@require_login
def cancel_booking(booking_id):
    user = current_user()
    try:
        booking = bookings_col.find_one({"_id": ObjectId(booking_id), "user_id": user["_id"]})
    except Exception:
        return jsonify({"error": "Invalid ID"}), 400
    if not booking:
        return jsonify({"error": "Not found"}), 404
    if booking["status"] == "confirmed":
        for sid in booking["seats"]:
            shows_col.update_one(
                {"_id": booking["show_id"], "seats.id": sid},
                {"$set": {"seats.$.booked": False}}
            )


    bookings_col.update_one({"_id": ObjectId(booking_id)}, {"$set": {"status": "cancelled"}})
    return jsonify({"message": "Booking cancelled"}), 200

# ── Frontend ──────────────────────────────────────────────────────────────────
@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")

@app.errorhandler(404)
def not_found(e):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Not found"}), 404
    return send_from_directory(app.static_folder, "index.html")

# ── Entry ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    seed_db()
    print("\n🎬  CineVault → http://localhost:5000\n")
    # 🔥 Cleanup old pending bookings
    expiry = datetime.datetime.now(datetime.UTC) - datetime.timedelta(minutes=15)

    bookings_col.delete_many({
        "status": "pending",
        "created_at": {"$lt": expiry}
    })
    app.run(debug=False, port=5000)
