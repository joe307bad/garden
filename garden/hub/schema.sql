-- What a team shares. The hub's Postgres runs this when it starts the first time; migrate.sh brings
-- an older hub up to date. Each row is one thing as JSON, kept apart by team.
CREATE TABLE apps (id text NOT NULL, team text NOT NULL, at text NOT NULL, app text NOT NULL, PRIMARY KEY (team, id));
CREATE TABLE tickets (id text NOT NULL, team text NOT NULL, at text NOT NULL, ticket text NOT NULL, PRIMARY KEY (team, id));
CREATE TABLE tests (id text NOT NULL, team text NOT NULL, at text NOT NULL, test text NOT NULL, PRIMARY KEY (team, id));
CREATE TABLE recordings (id text NOT NULL, team text NOT NULL, at text NOT NULL, recording text NOT NULL, PRIMARY KEY (team, id));
CREATE TABLE turns (id text NOT NULL, team text NOT NULL, at text NOT NULL, turn text NOT NULL, PRIMARY KEY (team, id));
CREATE TABLE machines (id text NOT NULL, team text NOT NULL, at text NOT NULL, report text NOT NULL, PRIMARY KEY (team, id));
-- What apps before 0.0.4 still send. Nothing reads them.
CREATE TABLE runs (id text NOT NULL, team text NOT NULL, product text NOT NULL, candidate text NOT NULL, instance text NOT NULL, started text NOT NULL, ready bigint NOT NULL, record text NOT NULL, PRIMARY KEY (team, id));
CREATE TABLE catalogues (id text NOT NULL, team text NOT NULL, at text NOT NULL, catalog text NOT NULL, PRIMARY KEY (team, id));
CREATE TABLE asks (id text NOT NULL, team text NOT NULL, at text NOT NULL, running bigint NOT NULL, PRIMARY KEY (team, id));
