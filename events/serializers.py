from rest_framework import serializers

from .models import Event, Reservation


class EventSerializer(serializers.ModelSerializer):
    reservations_count = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = ['id', 'title', 'venue', 'date', 'total_seats',
                  'available_seats', 'status', 'created_at', 'reservations_count']

    def get_reservations_count(self, obj):
        return obj.reservations.filter(status='confirmed').count()

    def validate(self, data):
        # A PATCH may send only one of the two fields, so use the saved
        # event's value for whichever one is missing.
        available = data.get('available_seats', getattr(self.instance, 'available_seats', 0))
        total = data.get('total_seats', getattr(self.instance, 'total_seats', 0))
        if available > total:
            raise serializers.ValidationError('available_seats cannot exceed total_seats.')
        return data


class ReservationSerializer(serializers.ModelSerializer):

    class Meta:
        model = Reservation
        fields = ['id', 'event', 'attendee_name', 'attendee_email',
                  'seats_reserved', 'status', 'created_at']
        read_only_fields = ['status', 'created_at']

    def validate_seats_reserved(self, value):
        if value < 1:
            raise serializers.ValidationError('Must reserve at least 1 seat.')
        return value

    def validate(self, data):
        # self.instance is None on create, and the saved reservation on PUT/PATCH.
        if self.instance:
            if self.instance.status == 'cancelled':
                raise serializers.ValidationError('Cannot edit a cancelled reservation.')
            if data.get('event', self.instance.event) != self.instance.event:
                raise serializers.ValidationError(
                    'Cannot move a reservation to another event. Cancel it and book again.'
                )
            event = self.instance.event
            # Seats this reservation already holds can be reused by it.
            seats_open = event.available_seats + self.instance.seats_reserved
            seats_wanted = data.get('seats_reserved', self.instance.seats_reserved)
        else:
            event = data['event']
            seats_open = event.available_seats
            seats_wanted = data['seats_reserved']

        if event.status not in ('upcoming', 'ongoing'):
            raise serializers.ValidationError(
                f'Cannot reserve seats for a {event.status} event.'
            )
        if seats_wanted > seats_open:
            raise serializers.ValidationError(f'Only {seats_open} seat(s) available.')
        return data

    def create(self, validated_data):
        # Deduct the seats and create the reservation in one place.
        event = validated_data['event']
        event.available_seats -= validated_data['seats_reserved']
        event.save()
        return Reservation.objects.create(**validated_data)

    def update(self, instance, validated_data):
        # If the seat count changed, adjust the event by the difference.
        new_seats = validated_data.get('seats_reserved', instance.seats_reserved)
        event = instance.event
        event.available_seats += instance.seats_reserved - new_seats
        event.save()
        validated_data.pop('event', None)
        return super().update(instance, validated_data)
