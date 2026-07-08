pipeline {
    agent any

    environment {
        APP_DIR = '/opt/testhub_platform'
    }

    stages {
        stage('Checkout') {
            steps {
                dir("${APP_DIR}") {
                    sh 'git pull origin main'
                }
            }
        }

        stage('Build & Deploy') {
            steps {
                dir("${APP_DIR}") {
                    sh 'docker compose up -d --build'
                }
            }
        }

        stage('Migrate') {
            steps {
                dir("${APP_DIR}") {
                    sh 'docker compose exec -T web python manage.py migrate --noinput'
                }
            }
        }

        stage('Health Check') {
            steps {
                dir("${APP_DIR}") {
                    sh 'sleep 15 && curl -f http://127.0.0.1:${WEB_PORT:-8080}/api/schema/ || exit 1'
                }
            }
        }
    }

    post {
        failure {
            dir("${APP_DIR}") {
                sh 'docker compose logs --tail=100 web celery'
            }
        }
    }
}
