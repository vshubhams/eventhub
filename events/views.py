from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Event, Reservation
from .serializers import EventSerializer, ReservationSerializer


class EventViewSet(viewsets.ModelViewSet):
    serializer_class = EventSerializer

    def get_queryset(self):
        queryset = Event.objects.all()
        status_param = self.request.query_params.get('status')
        venue_param = self.request.query_params.get('venue')
        if status_param:
            queryset = queryset.filter(status=status_param)
        if venue_param:
            queryset = queryset.filter(venue__icontains=venue_param)
        return queryset


class ReservationViewSet(viewsets.ModelViewSet):
    serializer_class = ReservationSerializer

    def get_queryset(self):
        queryset = Reservation.objects.all()
        event_id = self.request.query_params.get('event_id')
        if event_id:
            # Ignoring non-numeric ids here avoids a 500 on ?event_id=abc.
            if not event_id.isdecimal():
                return queryset.none()
            queryset = queryset.filter(event_id=event_id)
        return queryset

    # detail=True means the URL is /reservations/{id}/cancel/
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        reservation = self.get_object()
        if reservation.status == 'cancelled':
            return Response({'error': 'Already cancelled.'}, status=400)
        self.restore_seats(reservation)
        reservation.status = 'cancelled'
        reservation.save()
        return Response(self.get_serializer(reservation).data)

    def perform_destroy(self, instance):
        # Deleting a confirmed reservation must free its seats too.
        # A cancelled one already gave them back.
        if instance.status == 'confirmed':
            self.restore_seats(instance)
        instance.delete()

    def restore_seats(self, reservation):
        event = reservation.event
        event.available_seats += reservation.seats_reserved
        event.save()
