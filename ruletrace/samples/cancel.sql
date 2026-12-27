SELECT booking_id,
       CASE WHEN minutes_left > 1440 THEN 0 ELSE 50 END AS fee_rate
FROM bookings;
