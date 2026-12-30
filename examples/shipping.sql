SELECT purchase_id,
  CASE WHEN subtotal >= 5000 THEN 0 ELSE 500 END AS shipping_fee
FROM purchases;
