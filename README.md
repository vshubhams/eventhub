# EventHub

A backend API for a simple event ticketing platform, built with Django and Django REST Framework. Users can browse events, reserve seats and cancel reservations.

## How to run the project

Requires Python 3.12 or newer.

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

The API is at http://127.0.0.1:8000/api/. Each request is logged in the terminal, for example:

```
POST /api/reservations/ - 201 - 0.01s
```

Run the tests with `python manage.py test`.

To try the API in Postman, import `EventHub.postman_collection.json` and send the requests in order.

## What each endpoint does

### Events

| Method | URL | What it does |
|---|---|---|
| GET | `/api/events/` | List all events, earliest date first |
| GET | `/api/events/?status=upcoming` | List events with that status |
| GET | `/api/events/?venue=bangalore` | List events whose venue contains the text (any case) |
| POST | `/api/events/` | Create an event |
| GET | `/api/events/{id}/` | Get one event |
| PUT / PATCH | `/api/events/{id}/` | Update an event |
| DELETE | `/api/events/{id}/` | Delete an event and its reservations |

### Reservations

| Method | URL | What it does |
|---|---|---|
| GET | `/api/reservations/` | List all reservations, newest first |
| GET | `/api/reservations/?event_id=1` | List reservations for one event |
| POST | `/api/reservations/` | Reserve seats and deduct them from the event |
| GET | `/api/reservations/{id}/` | Get one reservation |
| PUT / PATCH | `/api/reservations/{id}/` | Update a reservation and adjust the event's seats |
| DELETE | `/api/reservations/{id}/` | Delete a reservation, restoring its seats if it was confirmed |
| POST | `/api/reservations/{id}/cancel/` | Cancel a reservation and restore its seats |

A reservation returns 400 if it asks for fewer than 1 seat, asks for more seats than are available, or is for a completed or cancelled event.

## Design decision

**Every way of changing a reservation keeps `available_seats` correct, not just create and cancel.**

`ModelViewSet` also provides PUT, PATCH and DELETE for reservations. By default these would leave the event's seat count alone: deleting a confirmed reservation would lose its seats for good, and changing 2 seats to 5 would give away 3 seats without counting them. So `ReservationSerializer.update()` adjusts the event by the difference, and `perform_destroy()` returns the seats of a confirmed reservation.

The alternative was to remove those methods from the API. I kept them so that people can correct a name or change their seat count without cancelling and booking again.

**Known limitation:** two requests arriving at the same moment could both read the same `available_seats` and overbook the event. A production version would use `transaction.atomic()` with `select_for_update()` to lock the event row.

## Postman screenshots

### Successful reservation (201 Created)

![Successful reservation](screenshots/1-reservation-201.png)

### Overbooking failure (400 Bad Request)

![Overbooking failure](screenshots/2-overbooking-400.png)

### Successful cancellation

![Successful cancellation](screenshots/3-cancel-200.png)
