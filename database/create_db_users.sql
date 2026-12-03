CREATE DATABASE IF NOT EXISTS friendapp      CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE DATABASE IF NOT EXISTS friendapp_test CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE DATABASE IF NOT EXISTS friendapp_demo CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE USER IF NOT EXISTS 'friendapp_runtime'@'%' IDENTIFIED BY 'friend_hss';
GRANT SELECT, INSERT, UPDATE ON friendapp.*      TO 'friendapp_runtime'@'%';
GRANT SELECT, INSERT, UPDATE ON friendapp_demo.* TO 'friendapp_runtime'@'%';

CREATE USER IF NOT EXISTS 'friendapp_test'@'%' IDENTIFIED BY 'friend_hsst';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, ALTER, INDEX, REFERENCES
  ON friendapp_test.* TO 'friendapp_test'@'%';

SHOW GRANTS FOR 'friendapp_runtime'@'%';
SHOW GRANTS FOR 'friendapp_test'@'%';
