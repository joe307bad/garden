-- What a team shares. The hub's Postgres runs this when it starts the first time.
CREATE TABLE runs (id text PRIMARY KEY, team text NOT NULL, product text NOT NULL, candidate text NOT NULL, instance text NOT NULL, started text NOT NULL, ready bigint NOT NULL, record text NOT NULL);
CREATE TABLE catalogues (id text PRIMARY KEY, team text NOT NULL, at text NOT NULL, catalog text NOT NULL);
CREATE TABLE asks (id text PRIMARY KEY, team text NOT NULL, at text NOT NULL, running bigint NOT NULL);
