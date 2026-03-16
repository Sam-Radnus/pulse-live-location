

**Project Overview & Feature Specification**

Version 1.0 • 11 March 2026

---

## Overview

A real-time fleet routing and dispatch platform built to handle high-frequency vehicle location writes, dynamic route optimization using OR-Tools, and live WebSocket delivery to dispatcher dashboards. The system is designed around a core Geospatial Write Buffer + Fan-out Engine that decouples write throughput from read delivery, making it horizontally scalable under variable vehicle loads.

Organizations/Warehouse's need fleet management system where people can register vehicles under organizations and monitor them when it moves from one place to another.

Functional Requirements:-
**1. Order Ingestion** A user places an order spanning one to N stores. The system accepts and validates the order.
**2. Driver Assignment** The store manager can manually assign a driver to an order, or the system can broadcast a request to available drivers (Uber-style matchmaking). A driver accepts, and the order binds to them.
**3. Route Planning & Cost Estimation** Once orders and drivers are assigned, the system generates optimized delivery routes and computes cost estimates for each route.
**4. Live Tracking & Map Feed** The system displays a real-time map showing delivery vehicle positions and order status.
- If a vehicle deviates from the planned route, the system alerts relevant stakeholders.
- If a vehicle is involved in a crash or goes offline, the system is notified and all associated order statuses update accordingly.
**5. Order Lifecycle & Status Management**  The system tracks each order through every state transition (placed, assigned, picked up, in transit, delivered, failed). Notifications are sent to relevant parties on every status change.
- An order cannot be marked as delivered at a store it was never routed to (delivery verification).
- If an order fails to deliver (vehicle crash, timeout, driver issue), the system handles reassignment or escalation.
The architecture prioritizes three concerns: write scalability under burst location ingestion, low-latency read delivery to dispatchers, and dynamic route reoptimization when vehicles deviate from assigned paths.



---

## Core Features

### 1. Real-Time Vehicle Tracking

Each active vehicle emits location pings every 2–3 seconds. The system ingests these writes into a Redis buffer rather than writing directly to the database, absorbing burst load without degrading read performance.

**Write Path:**

- Redis HSET stores current vehicle state: lat, lng, speed, heading, timestamp
- Sorted set tracks active vehicles with TTL-based staleness detection
- PostgreSQL receives batched flush every 5–10 seconds for route history

**Read Path:**

- Dispatcher dashboard receives WebSocket delta pushes — only vehicles that moved beyond threshold
- Parked or idle vehicles are suppressed from broadcast to reduce noise

### 2. Route Optimization (OR-Tools)

Dispatch optimization is handled by Google OR-Tools using a Vehicle Routing Problem (VRP) formulation. Optimization runs asynchronously — it is never in the hot path of location ingestion.

- Input constraints: vehicle capacity, delivery time windows, driver availability zones
- OR-Tools computes optimal stop assignments across the active fleet
- Computed routes stored in PostgreSQL and pushed to driver WebSocket channels
- Reoptimization triggered automatically on GPS deviation beyond configurable threshold
- Reoptimization job is async — dispatcher sees updated routes within seconds of trigger

### 3. Geospatial Write Buffer + Fan-out Engine

This is a live location feed service. The shared infrastructure component powering both tracking and dispatch. This is the core engineering contribution of the system.

| Feature             | Description                                                          |
| ------------------- | -------------------------------------------------------------------- |
| **emit()**          | Emits current location of a vehicle                                  |
| **ingest()**        | Accepts vehicle location payload, writes to Redis                    |
| **flush()**         | Batches Redis state to PostgreSQL on schedule                        |
| **compute_delta()** | Diffs current vs last broadcast state, filters stationary vehicles   |
| **fan_out()**       | Pushes delta to registered WebSocket consumer groups                 |
| **alert()**         | Analyzes current location for possible anomalies in driver behaviour |


Consumer groups are scoped: dispatcher dashboard receives fleet-wide position deltas; individual driver channels receive their own route updates. Same engine, different group targeting.

**Tech Stack**

- **Vehicle simulator:** Python script using `websockets` library. Locust for load testing at 10k connections.
- **Ingestion + query service:** FastAPI. WebSocket endpoint for vehicle connections and dashboard fan-out. REST endpoints for nearest-driver, zone queries, and driver status.
- **Write buffer + pub/sub:** Redis. `GEOADD` for current positions, Pub/Sub for dashboard fan-out, TTL for stale eviction.
- **Async drain:** Celery with Redis as broker. Batch inserts from Redis to PostGIS on interval.
- **Durable store:** PostGIS. `vehicle_location_history` table partitioned by date. Serves historical replay and route auditing.
- **Alert detection:** Celery Beat for periodic unresponsive driver scans. Shapely for route deviation checks inline in the FastAPI WebSocket consumer.
- **Dashboard frontend:** React + react-leaflet. WebSocket connection to FastAPI for live updates. Client-side LERP interpolation. Leaflet.markercluster for zoom-level clustering.
- **Observability:** Prometheus + Grafana.

**Hot path:** Vehicle → WebSocket → FastAPI → Redis GEOADD + Pub/Sub → FastAPI (dashboard WebSocket) → React map.

**Cold path:** Redis → Celery batch task → PostGIS.

**Query path:** Dashboard → REST → FastAPI → Redis `GEORADIUS`/`GEOSEARCH` → response.


### 4. Driver Matchmaking(Optional)

The store manager will raise request for delivery of an order and if a driver accepts it the system should automatically assign that order to the driver. This needs to be atomic and no two drivers should be assigned the same order.

| Feature       | Description                                                              |
| ------------- | ------------------------------------------------------------------------ |
| **request()** | Fans-out the order details to delivery team                              |
| **accept()**  | Acknowledges a request and asks to be considered for delivering an order |
| **assign()**  | assigns a order to a delivery vehicle                                    |

---

## Technical Stack

| Component              | Technology                                                     |
| ---------------------- | -------------------------------------------------------------- |
| **Backend**            | Django + Django Channels                                       |
| **Route Optimization** | Google OR-Tools (VRP solver)                                   |
| **Live State**         | Redis — write buffer, current vehicle positions, pub/sub       |
| **Persistent Storage** | PostgreSQL + PostGIS — route history, geospatial queries       |
| **WebSockets**         | Django Channels — dispatcher dashboard + driver route delivery |
| **Task Queue**         | Celery — async reoptimization jobs, PostgreSQL flush scheduler |
| **Containerization**   | Docker + Docker Compose                                        |

---

## Architecture Flow

### Location Ingestion Path

1. Vehicle client POSTs location ping to REST endpoint
2. Endpoint writes to Redis (HSET + ZADD) — synchronous, fast
3. Celery beat task flushes Redis state to PostgreSQL every N seconds
4. Fan-out engine diffs state and broadcasts delta to dispatcher WebSocket group

### Route Deviation & Reoptimization Path

1. Fan-out engine compares live vehicle position against stored route geometry
2. If deviation exceeds threshold, async Celery task is triggered
3. OR-Tools recomputes optimal assignments for affected vehicles
4. Updated route written to PostgreSQL and pushed via WebSocket to driver

---

## Key Engineering Decisions

### Flush Interval Tradeoff

Flush interval is a tunable parameter with a real tradeoff: shorter intervals (2s) give fresher PostgreSQL history but higher write load; longer intervals (10s) reduce load but introduce staleness in route deviation detection. The system uses Redis as the source of truth for live state and accepts slightly stale PostgreSQL for history queries.

### Delta Compression

Broadcasting full fleet state every N seconds to every dispatcher is wasteful. The fan-out engine computes a position delta and suppresses vehicles that have not moved beyond a configurable distance threshold since the last broadcast. This reduces WebSocket payload size significantly under real fleet conditions where many vehicles are stationary or in traffic.

### Geohash Precision

Geohash precision level determines the spatial resolution of zone-based queries (driver assignment by zone, geofencing). Precision 6 (~1.2km cells) is used for zone assignment; precision 8 (~38m cells) is used for proximity queries. The system stores both in Redis for fast lookup without recomputation.

---

## Out of Scope (V1)

- Driver mobile application — location pings are simulated via script in V1
- Billing or payroll calculation per route
- Multi-tenant support — single organization fleet assumed
- ML-based ETA prediction — OR-Tools provides distance-based ETA only