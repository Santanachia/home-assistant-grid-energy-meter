--CREATE VIEW statistics_useless AS

SELECT
    m.statistic_id
  , c.id
  , DATETIME(p.start) AS start
  , DATETIME(n.start) AS end
  , p.mean, p.min, p.max, p.last_reset, p.state, p.sum
--SELECT m.statistic_id, p.*, c.*, n.*
FROM statistics_meta AS m
INNER JOIN statistics AS c ON c.metadata_id = m.id
INNER JOIN statistics AS p ON p.id = (SELECT MAX(t.id) FROM statistics AS t WHERE t.metadata_id = m.id AND t.id < c.id)
INNER JOIN statistics AS n ON n.id = (SELECT MIN(t.id) FROM statistics AS t WHERE t.metadata_id = m.id AND t.id > c.id)
WHERE IFNULL(p.mean, 0) = IFNULL(n.mean, 0)
  AND IFNULL(p.min, 0) = IFNULL(n.min, 0)
  AND IFNULL(p.max, 0) = IFNULL(n.max, 0)
  AND IFNULL(p.last_reset, 0) = IFNULL(n.last_reset, 0)
  AND IFNULL(p.state, 0) = IFNULL(n.state, 0)
  AND IFNULL(p.sum, 0) = IFNULL(n.sum, 0)
  AND DATE(c.start) < DATE('now', 'start of day', '-3 months')
  
  
--drop view statistics_useless
--DELETE FROM statistics WHERE id IN (select ID FROM "statistics_useless")
SELECT count(*) FROM "statistics_useless"