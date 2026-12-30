SELECT s.sale_id,
  CASE WHEN a.tier = 'gold' OR s.subtotal >= 5000
       THEN 0 ELSE 500 END AS shipping_fee
FROM sales s JOIN accounts a ON a.account_id = s.account_id;
