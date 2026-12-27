-- What a team shares. The hub's Postgres runs this when it starts the first time.
CREATE TABLE runs (id text NOT NULL, team text NOT NULL, product text NOT NULL, candidate text NOT NULL, instance text NOT NULL, started text NOT NULL, ready bigint NOT NULL, record text NOT NULL, PRIMARY KEY (team, id));
CREATE TABLE catalogues (id text NOT NULL, team text NOT NULL, at text NOT NULL, catalog text NOT NULL, PRIMARY KEY (team, id));
CREATE TABLE asks (id text NOT NULL, team text NOT NULL, at text NOT NULL, running bigint NOT NULL, PRIMARY KEY (team, id));
CREATE TABLE machines (id text NOT NULL, team text NOT NULL, at text NOT NULL, report text NOT NULL, PRIMARY KEY (team, id));
