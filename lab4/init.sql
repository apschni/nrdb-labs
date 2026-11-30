CREATE DATABASE IF NOT EXISTS shop;

CREATE TABLE IF NOT EXISTS shop.orders
(
    order_id UInt64,
    created_at DateTime('UTC'),
    category LowCardinality(String),
    channel LowCardinality(String),
    status Enum8('paid' = 1, 'cancelled' = 2),
    amount Decimal(12, 2)
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(created_at)
ORDER BY (created_at, category, order_id);

CREATE USER IF NOT EXISTS grafana IDENTIFIED BY 'lab4-reader'
SETTINGS readonly = 1, max_execution_time = 10 CHANGEABLE_IN_READONLY;

GRANT SELECT ON shop.orders TO grafana;

CREATE USER IF NOT EXISTS shop_writer IDENTIFIED BY 'lab4-writer';

GRANT INSERT ON shop.orders TO shop_writer;
