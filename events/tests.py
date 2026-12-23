from rest_framework.test import APITestCase

from .models import Event, Reservation


class EventHubTests(APITestCase):

    def setUp(self):
        self.event = Event.objects.create(
            title='PyCon India', venue='NIMHANS, Bangalore', date='2027-09-20',
            total_seats=5, available_seats=5,
        )
        self.finished = Event.objects.create(
            title='Old Meetup', venue='Delhi', date='2024-01-01',
            total_seats=10, available_seats=10, status='completed',
        )

    def reserve(self, seats, event=None):
        return self.client.post('/api/reservations/', {
            'event': (event or self.event).id,
            'attendee_name': 'Priya Sharma',
            'attendee_email': 'priya@example.com',
            'seats_reserved': seats,
        }, format='json')

    def assertSeats(self, expected):
        self.event.refresh_from_db()
        self.assertEqual(self.event.available_seats, expected)

    # Events

    def test_create_event(self):
        data = {'title': 'A', 'venue': 'B', 'date': '2027-01-01',
                'total_seats': 10, 'available_seats': 10}
        self.assertEqual(self.client.post('/api/events/', data, format='json').status_code, 201)
        data['available_seats'] = 11
        self.assertEqual(self.client.post('/api/events/', data, format='json').status_code, 400)

    def test_list_and_filter_events(self):
        self.assertEqual(len(self.client.get('/api/events/').data), 2)
        by_status = self.client.get('/api/events/?status=completed').data
        self.assertEqual([e['title'] for e in by_status], ['Old Meetup'])
        by_venue = self.client.get('/api/events/?venue=bangalore').data
        self.assertEqual([e['title'] for e in by_venue], ['PyCon India'])

    def test_patch_event_with_one_seat_field(self):
        url = f'/api/events/{self.event.id}/'
        self.assertEqual(self.client.patch(url, {'available_seats': 3}, format='json').status_code, 200)
        self.assertEqual(self.client.patch(url, {'available_seats': 6}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(url, {'total_seats': 2}, format='json').status_code, 400)

    # Reservations

    def test_reserve_deducts_seats(self):
        response = self.reserve(2)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['status'], 'confirmed')
        self.assertSeats(3)
        event = self.client.get(f'/api/events/{self.event.id}/').data
        self.assertEqual(event['reservations_count'], 1)

    def test_overbooking_returns_400(self):
        self.reserve(4)
        response = self.reserve(2)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['non_field_errors'], ['Only 1 seat(s) available.'])
        self.assertSeats(1)

    def test_invalid_reservations(self):
        self.assertEqual(self.reserve(0).status_code, 400)
        self.assertEqual(self.reserve(1, self.finished).status_code, 400)
        self.assertEqual(Reservation.objects.count(), 0)

    def test_cancel_restores_seats_only_once(self):
        url = f"/api/reservations/{self.reserve(2).data['id']}/cancel/"
        response = self.client.post(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], 'cancelled')
        self.assertSeats(5)
        self.assertEqual(self.client.post(url).status_code, 400)
        self.assertSeats(5)

    def test_filter_reservations_by_event(self):
        self.reserve(1)
        self.assertEqual(len(self.client.get(f'/api/reservations/?event_id={self.event.id}').data), 1)
        self.assertEqual(len(self.client.get(f'/api/reservations/?event_id={self.finished.id}').data), 0)
        self.assertEqual(len(self.client.get('/api/reservations/?event_id=abc').data), 0)

    def test_edit_reservation_adjusts_seats(self):
        url = f"/api/reservations/{self.reserve(2).data['id']}/"
        self.assertEqual(self.client.patch(url, {'attendee_name': 'P'}, format='json').status_code, 200)
        self.assertSeats(3)
        self.assertEqual(self.client.patch(url, {'seats_reserved': 5}, format='json').status_code, 200)
        self.assertSeats(0)
        self.assertEqual(self.client.patch(url, {'seats_reserved': 6}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(url, {'event': self.finished.id}, format='json').status_code, 400)
        self.assertSeats(0)

    def test_delete_restores_seats_unless_already_cancelled(self):
        first = f"/api/reservations/{self.reserve(2).data['id']}/"
        self.assertEqual(self.client.delete(first).status_code, 204)
        self.assertSeats(5)
        second = f"/api/reservations/{self.reserve(2).data['id']}/"
        self.client.post(second + 'cancel/')
        self.client.delete(second)
        self.assertSeats(5)

    # Middleware

    def test_requests_are_logged(self):
        with self.assertLogs('events.middleware', level='INFO') as logs:
            self.client.get('/api/events/')
        self.assertIn('GET /api/events/ - 200', logs.output[0])
