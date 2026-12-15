#!/bin/bash
export AWS_DEFAULT_REGION=us-east-1
export DB_HOST=$(aws ssm get-parameter --name /sis/db_host --query Parameter.Value --output text)
export DB_USER=admin
export DB_PASS=$(aws ssm get-parameter --name /sis/db_pass --with-decryption --query Parameter.Value --output text)
cd /opt/sis/api
exec python3 -m gunicorn -w 2 -b 0.0.0.0:5000 app:app
