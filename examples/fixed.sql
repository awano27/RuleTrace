SELECT o.order_id, p.payment_id, p.amount
FROM orders o
JOIN payments p
  ON p.pay_store = o.order_store
 AND p.ref_no = o.order_no;
