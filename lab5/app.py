import asyncio
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from time import perf_counter, time
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path as PathParameter
from fastapi.responses import JSONResponse, Response
from neo4j import AsyncGraphDatabase, Query
from neo4j.exceptions import DriverError, Neo4jError
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest


REQUESTS = Counter("api_requests_total", "API responses", ["route", "status"])
LATENCY = Histogram("api_request_duration_seconds", "API request duration", ["route"], buckets=(.005, .01, .025, .05, .1, .25, .5, 1, 2.5, 5))
QUERIES = Histogram("neo4j_query_duration_seconds", "Cypher duration observed by the API", ["operation"], buckets=(.001, .005, .01, .025, .05, .1, .25, .5, 1, 2.5, 5))
DB_UP = Gauge("neo4j_up", "Last graph probe succeeded")
USERS = Gauge("neo4j_users", "User nodes")
MOVIES = Gauge("neo4j_movies", "Movie nodes")
LIKES = Gauge("neo4j_likes", "LIKES relationships")
PROBE_TIME = Gauge("neo4j_last_probe_timestamp_seconds", "Last completed graph probe")


async def query(statement, operation, **parameters):
    started = perf_counter()
    try:
        async with app.state.driver.session(database="neo4j") as session:
            result = await session.run(Query(statement, timeout=30 if operation == "seed" else 3), **parameters)
            return await result.data()
    finally:
        QUERIES.labels(operation).observe(perf_counter() - started)


async def monitor():
    while True:
        try:
            rows = await query("""
                MATCH (u:User) WITH count(u) AS users
                MATCH (m:Movie) WITH users, count(m) AS movies
                MATCH ()-[r:LIKES]->()
                RETURN users, movies, count(r) AS likes
            """, "probe")
            USERS.set(rows[0]["users"])
            MOVIES.set(rows[0]["movies"])
            LIKES.set(rows[0]["likes"])
            DB_UP.set(1)
        except (DriverError, Neo4jError, TimeoutError):
            DB_UP.set(0)
        PROBE_TIME.set(time())
        await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app):
    async with AsyncGraphDatabase.driver(
        "bolt://neo4j:7687", auth=("neo4j", "lab5-password"),
        max_connection_pool_size=40, connection_acquisition_timeout=3,
    ) as driver:
        app.state.driver = driver
        app.state.write_lock = asyncio.Lock()
        await driver.verify_connectivity()
        for statement in Path("init.cypher").read_text().split(";"):
            if statement.strip():
                await query(statement, "seed")
        for route in ("/users/{user_id}/recommendations", "/users/{user_id}/likes/{movie_id}"):
            REQUESTS.labels(route, "200").inc(0)
            REQUESTS.labels(route, "503").inc(0)
            LATENCY.labels(route)
        task = asyncio.create_task(monitor())
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task


app = FastAPI(title="Movie recommendations", lifespan=lifespan)
PositiveId = Annotated[int, PathParameter(ge=1)]


@app.middleware("http")
async def measure(request, call_next):
    if request.url.path in ("/health", "/metrics"):
        return await call_next(request)
    started = perf_counter()
    response = await call_next(request)
    route = request.scope["route"].path if "route" in request.scope else "unmatched"
    REQUESTS.labels(route, str(response.status_code)).inc()
    LATENCY.labels(route).observe(perf_counter() - started)
    return response


async def database_unavailable(request, error):
    return JSONResponse(status_code=503, content={"detail": "Graph database unavailable"})


app.add_exception_handler(DriverError, database_unavailable)
app.add_exception_handler(Neo4jError, database_unavailable)


@app.get("/health")
async def health():
    rows = await query("RETURN 1 AS ok", "health")
    return {"status": "ok" if rows[0]["ok"] == 1 else "error"}


@app.get("/metrics", include_in_schema=False)
async def metrics():
    return Response(generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})


@app.get("/users/{user_id}/recommendations")
async def recommendations(user_id: PositiveId):
    rows = await query("""
        MATCH (u:User {id: $user_id})
        OPTIONAL MATCH (u)-[:LIKES]->(:Movie)<-[:LIKES]-(peer:User)-[:LIKES]->(movie:Movie)
        WHERE peer <> u AND NOT EXISTS { MATCH (u)-[:LIKES]->(movie) }
        WITH u, movie, count(DISTINCT peer) AS score
        ORDER BY score DESC, movie.id
        LIMIT 5
        RETURN u.id AS user_id, collect(movie { .id, .title, .genre, score: score }) AS recommendations
    """, "recommendations", user_id=user_id)
    if not rows:
        raise HTTPException(status_code=404, detail="User not found")
    return rows[0]


@app.put("/users/{user_id}/likes/{movie_id}")
async def like(user_id: PositiveId, movie_id: PositiveId):
    async with app.state.write_lock:
        rows = await query("""
            MATCH (u:User {id: $user_id}), (m:Movie {id: $movie_id})
            MERGE (u)-[:LIKES]->(m)
            RETURN u.id AS user_id, m.id AS movie_id
        """, "like", user_id=user_id, movie_id=movie_id)
    if not rows:
        raise HTTPException(status_code=404, detail="User or movie not found")
    return rows[0]
