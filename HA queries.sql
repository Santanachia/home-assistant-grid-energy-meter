CREATE OR REPLACE VIEW statistics_useless AS

SELECT id
FROM (
  SELECT
      c.id
    -- , m.statistic_id
    -- , c.start_ts
    -- , c.mean
    -- , c.min
    -- , c.max
    -- , c.last_reset_ts
    -- , c.state
    -- , c.sum
    , ROW_NUMBER() OVER (PARTITION BY c.metadata_id, c.mean, c.min, c.max, c.last_reset_ts, c.state, c.sum ORDER BY c.start_ts ASC) AS rn_asc
    , ROW_NUMBER() OVER (PARTITION BY c.metadata_id, c.mean, c.min, c.max, c.last_reset_ts, c.state, c.sum ORDER BY c.start_ts DESC) AS rn_desc
    , COUNT(*) OVER (PARTITION BY c.metadata_id, c.mean, c.min, c.max, c.last_reset_ts, c.state, c.sum) AS dup_count
  FROM statistics_meta AS m
  INNER JOIN statistics AS c ON c.metadata_id = m.id
  WHERE c.start_ts < UNIX_TIMESTAMP(DATE_SUB(NOW(), INTERVAL 3 MONTH))
    -- AND m.statistic_id = 'sensor.a1mini_0309da461100025_bed_target_temperature'
) AS t
WHERE dup_count > 2
  AND rn_asc > 1
  AND rn_desc > 1
--ORDER BY statistic_id, start_ts DESC

--drop view statistics_useless
--DELETE FROM statistics WHERE id IN (select ID FROM "statistics_useless")
--SELECT count(*) FROM "statistics_useless"
