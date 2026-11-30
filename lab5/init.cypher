CREATE CONSTRAINT user_id IF NOT EXISTS FOR (u:User) REQUIRE u.id IS UNIQUE;

CREATE CONSTRAINT movie_id IF NOT EXISTS FOR (m:Movie) REQUIRE m.id IS UNIQUE;

UNWIND range(1, 200) AS id
MERGE (u:User {id: id})
SET u.name = 'User ' + toString(id);

UNWIND range(1, 80) AS id
MERGE (m:Movie {id: id})
SET m.title = 'Movie ' + toString(id),
    m.genre = ['Drama', 'Comedy', 'SciFi', 'Animation'][toInteger((id - 1) / 20)];

MATCH (u:User)
UNWIND range(0, 5) AS offset
WITH u, (u.id % 4) * 20 + (toInteger(u.id / 4) + offset * 3) % 20 + 1 AS movie_id
MATCH (m:Movie {id: movie_id})
MERGE (u)-[:LIKES]->(m);
