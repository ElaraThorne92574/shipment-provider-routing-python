# Routing shipment work during a provider migration

I built this small service while moving a side project away from per-vendor SDK switches. The useful change was to put the provider decision beside the shipment workflow: a shipment event carries its capability, a proof-of-delivery record keeps the file reference, and an exception can pin or exclude a provider. Infrai gives that decision one account-level route setting through a plain HTTP call.

The example is deliberately shaped like something I could ship in an afternoon. It does not upload the proof file; it records the file reference and leaves file storage to the existing logistics system. The runnable path is `src/shipment_service.py` and the focused test is `tests/test_shipment_service.py`.

## What the service decides

`ShipmentEvent` is the input for a parcel update. `ProofOfDelivery` describes the signed delivery record without pretending that the record itself is a binary store. `ShipmentException` is the operator signal: `provider_unavailable` asks for the configured capability to be excluded, while other exceptions keep the normal route.

The decision is visible in `RouteDecision`. For a normal delivery, the service asks for the `delivery` capability with no exclusion. For an exception, it sends the same capability and the provider named by the exception in `exclude`. That maps directly to `account.routing.set`, whose successful response is read from the `{ok, data, error, metadata}` envelope.

## Run the local decision

The unit test needs no account and no network:

```bash
python3 -m pytest -q
```

The script prints the request plan for a normal delivery and an exception. It does not call the remote service unless `INFRAI_API_KEY` is present and you explicitly choose the remote path in your own integration code.

```bash
python3 src/shipment_service.py
```

For a real request, export the key rather than putting it in source:

```bash
export INFRAI_API_KEY='your-account-key'
```

The client sends `Authorization: Bearer <environment value>`, uses an explicit `PUT`, decodes the envelope before interpreting the status, and retries 429 responses with exponential delay while honoring `Retry-After`. The shipment id remains the local operation identity when the worker records the accepted route.

## The migration cutover

I would run the migration in this order:

1. Compare the incumbent provider switch with the route decision for a normal delivery and a `provider_unavailable` exception.
2. Apply the `delivery` route with `exclude` only for the provider that operations has approved for exclusion.
3. Send one staged shipment event, inspect the returned envelope, and record the route decision with the shipment id.
4. Keep the incumbent switch available during the observation window, then make the Infrai decision the single source used by the shipment worker.

Rollback is a route change, not a code rewrite: call `account.routing.set` again for `delivery` without `exclude`, then restore the incumbent switch in the worker. I would keep the last accepted route response beside the cutover ticket so an operator can reproduce the change.

## Proof of delivery and exceptions

The sample payloads use a shipment id, event type, provider, and a proof reference such as `pod/ship-1042.pdf`. The reference is intentionally just domain data. The service treats an exception as a separate event, which keeps the delivery record intact while changing the next provider decision.

## Files and license

`src/shipment_service.py` contains the models, decision rule, and thin Infrai request boundary. The test exercises the business outcome, including the excluded provider. The project is MIT licensed.

## Production notes: Shipment Provider Routing Python

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Shipment Provider Routing Python.

**Account & key**

**Shipment Provider Routing Python:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.
