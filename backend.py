import json
import os
import uuid
from datetime import date as date_type
from threading import Lock
from typing import Optional, List

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel


DB_DIR = os.path.join(os.path.dirname(__file__), "data")
DB_PATH = os.path.join(DB_DIR, "db.json")

db_lock = Lock()


def init_db():
    os.makedirs(DB_DIR, exist_ok=True)
    if not os.path.exists(DB_PATH):
        write_db({"bookings": []})


def read_db():
    with db_lock:
        with open(DB_PATH, "r", encoding="utf-8") as file:
            return json.load(file)


def write_db(data):
    with db_lock:
        with open(DB_PATH, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)


def generate_id():
    return str(uuid.uuid4())


ROOMS = [
    {
        "id": "mini-room",
        "name": "Mini room",
        "description": "Небольшая комната для бизнес-встреч",
        "capacity": "4-6 человек",
        "features": ["Телевизор для презентаций", "Быстрый wi-fi"],
        "totalSlots": 5,
        "freeSlots": 0,
    },
    {
        "id": "standart-room",
        "name": "Standart room",
        "description": "Средняя комната для бизнес-встреч",
        "capacity": "8-10 человек",
        "features": ["Большой проектор для презентаций", "Быстрый wi-fi"],
        "totalSlots": 10,
        "freeSlots": 5,
    },
    {
        "id": "big-room",
        "name": "Big room",
        "description": "Большая комната для бизнес-встреч и больших собраний",
        "capacity": "10-20 человек",
        "features": ["Большая интерактивная стена для презентаций", "Быстрый wi-fi"],
        "totalSlots": 5,
        "freeSlots": 4,
    },
    {
        "id": "booth-room",
        "name": "Переговорная кабинка",
        "description": "Маленькая комната на двоих для индивидуальных встреч.",
        "capacity": "1-2 человека",
        "features": ["Шумоизоляция", "Быстрый wi-fi"],
        "totalSlots": 10,
        "freeSlots": 7,
    },
]


class RoomOut(BaseModel):
    id: str
    name: str
    description: str
    capacity: str
    features: List[str]
    totalSlots: int
    freeSlots: int
    bookedToday: bool = False


class BookingCreate(BaseModel):
    roomId: str
    date: str
    startTime: str
    endTime: str
    bookedBy: Optional[str] = "Гость"


class BookingOut(BaseModel):
    id: str
    roomId: str
    date: str
    startTime: str
    endTime: str
    bookedBy: str


app = FastAPI(title="Room Booking API", version="3.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()


@app.get("/api/rooms", response_model=List[RoomOut])
def list_rooms():
    db = read_db()
    today = date_type.today().isoformat()

    result = []
    for room in ROOMS:
        booked_today = any(
            b["roomId"] == room["id"] and b["date"] == today for b in db["bookings"]
        )
        result.append(RoomOut(**room, bookedToday=booked_today))
    return result


@app.get("/api/bookings", response_model=List[BookingOut])
def list_bookings():
    return read_db()["bookings"]


@app.post("/api/bookings", status_code=status.HTTP_201_CREATED)
def create_booking(booking: BookingCreate):
    if booking.startTime >= booking.endTime:
        raise HTTPException(400, "Время окончания должно быть позже времени начала.")

    room_exists = any(r["id"] == booking.roomId for r in ROOMS)
    if not room_exists:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Комната не найдена.")

    db = read_db()

    def overlaps(b):
        same_room_and_date = b["roomId"] == booking.roomId and b["date"] == booking.date
        time_overlap = booking.startTime < b["endTime"] and booking.endTime > b["startTime"]
        return same_room_and_date and time_overlap

    if any(overlaps(b) for b in db["bookings"]):
        raise HTTPException(status.HTTP_409_CONFLICT, "Комната уже забронирована на это время.")

    new_booking = {
        "id": generate_id(),
        "roomId": booking.roomId,
        "date": booking.date,
        "startTime": booking.startTime,
        "endTime": booking.endTime,
        "bookedBy": booking.bookedBy or "Гость",
    }
    db["bookings"].append(new_booking)
    write_db(db)

    return {"message": "Комната успешно забронирована!", "booking": new_booking}


@app.delete("/api/bookings/{booking_id}")
def delete_booking(booking_id: str):
    db = read_db()

    booking_exists = any(b["id"] == booking_id for b in db["bookings"])
    if not booking_exists:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Бронирование не найдено.")

    db["bookings"] = [b for b in db["bookings"] if b["id"] != booking_id]
    write_db(db)

    return {"message": "Бронирование удалено."}


@app.get("/")
def root():
    return {"status": "ok", "message": "Room Booking API работает."}