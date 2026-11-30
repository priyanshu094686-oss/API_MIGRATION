# PayFlow SDK Changelog (v1.0 -> v2.0)

## Breaking Changes

- `PayFlowClient.charge_card` -> `PayFlowClient.create_payment`
  - Parameter `card_token` renamed to `payment_token`
  - Parameter `amount_usd` renamed to `amount_cents`
  - Response key `tx_id` -> `transaction_id`

- `PayFlowClient.get_tx_status` -> `PayFlowClient.fetch_payment_status`
  - Parameter `tx_id` renamed to `transaction_id`

- `LegacyReceiptFormatter` was removed in v2.0; use structured JSON receipts instead.
