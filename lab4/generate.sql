TRUNCATE TABLE shop.orders;

INSERT INTO shop.orders
WITH
    toUInt32(sqrt(cityHash64(number, 1) % 1000000 / 1000000.) * 30) AS day,
    cityHash64(number, 2) % 86400 AS second,
    cityHash64(number, 3) % 10 AS category_index,
    cityHash64(number, 4) % 10 AS channel_index,
    cityHash64(number, 5) % 100 AS cancellation,
    cityHash64(number, 6) % 150000 AS price
SELECT
    number + 1,
    toDateTime(toDate(now('UTC')) - 30, 'UTC') + toIntervalDay(day) + toIntervalSecond(second),
    multiIf(category_index < 4, 'Stationery', category_index < 7, 'Books', category_index < 9, 'Home', 'Electronics'),
    multiIf(channel_index < 5, 'Organic', channel_index < 8, 'Ads', 'Email'),
    if(cancellation < if(day >= 27 AND channel_index >= 5 AND channel_index < 8, 30, 7), 'cancelled', 'paid'),
    toDecimal64(multiIf(category_index < 4, 200, category_index < 7, 500, category_index < 9, 1500, 5000), 2)
        + toDecimal64(price, 2) / 100
FROM numbers(100000);
