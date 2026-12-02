SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS activity_members;
DROP TABLE IF EXISTS activities;
DROP TABLE IF EXISTS user_clusters;
DROP TABLE IF EXISTS cluster_models;
DROP TABLE IF EXISTS friendships;
DROP TABLE IF EXISTS user_interests;
DROP TABLE IF EXISTS interests;
DROP TABLE IF EXISTS users;
SET FOREIGN_KEY_CHECKS = 1;

CREATE TABLE users (
  user_id            INT          NOT NULL AUTO_INCREMENT,
  username           VARCHAR(32)  NOT NULL,
  location           VARCHAR(16)  NOT NULL,
  gender             VARCHAR(32)  NULL,
  same_location_only BOOLEAN      NOT NULL DEFAULT FALSE,
  PRIMARY KEY (user_id),
  UNIQUE KEY uq_users_username (username),
  CONSTRAINT ck_users_location CHECK (location IN ('evanston', 'chicago'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE interests (
  code VARCHAR(32) NOT NULL,
  PRIMARY KEY (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

INSERT INTO interests (code) VALUES
  ('music'), ('sports'), ('gaming'), ('reading'),
  ('hiking'), ('movies'), ('cooking'), ('photography');

CREATE TABLE user_interests (
  user_id       INT         NOT NULL,
  interest_code VARCHAR(32) NOT NULL,
  PRIMARY KEY (user_id, interest_code),
  CONSTRAINT fk_ui_user     FOREIGN KEY (user_id)       REFERENCES users (user_id),
  CONSTRAINT fk_ui_interest FOREIGN KEY (interest_code) REFERENCES interests (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Undirected edge stored once, with user_low < user_high
CREATE TABLE friendships (
  user_low  INT NOT NULL,
  user_high INT NOT NULL,
  PRIMARY KEY (user_low, user_high),
  KEY ix_friend_high (user_high),
  CONSTRAINT fk_f_low  FOREIGN KEY (user_low)  REFERENCES users (user_id),
  CONSTRAINT fk_f_high FOREIGN KEY (user_high) REFERENCES users (user_id),
  CONSTRAINT ck_f_order CHECK (user_low < user_high)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE cluster_models (
  model_version       VARCHAR(36)  NOT NULL,
  k                   INT          NOT NULL,
  s3_key              VARCHAR(255) NOT NULL,
  trained_at          DATETIME     NOT NULL,   -- UTC
  training_user_count INT          NOT NULL,
  PRIMARY KEY (model_version),
  UNIQUE KEY uq_cm_s3_key (s3_key),
  CONSTRAINT ck_cm_k CHECK (k BETWEEN 1 AND 10)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE user_clusters (
  user_id       INT         NOT NULL,
  model_version VARCHAR(36) NOT NULL,
  cluster_id    INT         NOT NULL,
  distance      DOUBLE      NOT NULL,
  PRIMARY KEY (user_id, model_version),
  KEY ix_uc_model (model_version, cluster_id),
  CONSTRAINT fk_uc_user  FOREIGN KEY (user_id)       REFERENCES users (user_id),
  CONSTRAINT fk_uc_model FOREIGN KEY (model_version) REFERENCES cluster_models (model_version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE activities (
  activity_id   INT          NOT NULL AUTO_INCREMENT,
  organizer_id  INT          NOT NULL,
  title         VARCHAR(100) NOT NULL,
  interest_code VARCHAR(32)  NOT NULL,
  location      VARCHAR(16)  NOT NULL,
  capacity      INT          NOT NULL,
  PRIMARY KEY (activity_id),
  CONSTRAINT fk_a_org      FOREIGN KEY (organizer_id)  REFERENCES users (user_id),
  CONSTRAINT fk_a_interest FOREIGN KEY (interest_code) REFERENCES interests (code),
  CONSTRAINT ck_a_location CHECK (location IN ('evanston', 'chicago')),
  CONSTRAINT ck_a_capacity CHECK (capacity BETWEEN 2 AND 20)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE activity_members (
  activity_id INT        NOT NULL,
  user_id     INT        NOT NULL,
  status      VARCHAR(8) NOT NULL,
  pick_step   INT        NOT NULL,
  score       DOUBLE     NULL,
  PRIMARY KEY (activity_id, user_id),
  UNIQUE KEY uq_am_step (activity_id, pick_step),
  CONSTRAINT fk_am_activity FOREIGN KEY (activity_id) REFERENCES activities (activity_id),
  CONSTRAINT fk_am_user     FOREIGN KEY (user_id)     REFERENCES users (user_id),
  CONSTRAINT ck_am_status CHECK (status IN ('pending', 'accepted', 'rejected'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
