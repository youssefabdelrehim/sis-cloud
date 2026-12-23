# SIS Cloud – Student Information System & Course Registration Portal
ECE4307 Cloud Computing final project (case study No. 23).

Architecture: Cloudflare -> ALB -> ECS Fargate (sis-web, sis-api) -> RDS MySQL (+ optional ElastiCache Redis seat counters).

- api/ : Flask API (stateless) + Dockerfile + smoke test
- web/ : static page served by nginx container + Dockerfile
- db/  : MySQL schema and sample data (load from the Jump Server)
- .github/workflows/deploy.yml : CI/CD (test -> build -> push to ECR -> deploy to ECS)

Deployed via GitHub Actions + ECS Fargate
CI/CD: tests run on every PR; deploy runs on push to main or manually.
