// CI/CD for MiniBank: Build -> Scan -> Push -> Deploy (Helm)
// Needs 2 Jenkins credentials: 'dockerhub-creds' (username + access token) and 'kubeconfig' (secret file)
pipeline {
  agent any

  stages {
    stage('Build') {
      steps {
        withCredentials([usernamePassword(credentialsId: 'dockerhub-creds', usernameVariable: 'DH_USER', passwordVariable: 'DH_PASS')]) {
          script {
            env.REPO = env.DH_USER
            env.TAG  = env.GIT_COMMIT ? env.GIT_COMMIT.take(7) : env.BUILD_NUMBER   // immutable tag = commit
          }
        }
        sh 'docker build -t $REPO/minibank-backend:$TAG --build-arg VERSION=$TAG backend'
        sh 'docker build -t $REPO/minibank-frontend:$TAG frontend'
      }
    }

    stage('Scan') {
      steps {
        sh '''
          for img in minibank-backend minibank-frontend; do
            docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:0.58.1 \
              image --severity CRITICAL --ignore-unfixed --exit-code 1 $REPO/$img:$TAG
          done
        '''
      }
    }

    stage('Push') {
      steps {
        withCredentials([usernamePassword(credentialsId: 'dockerhub-creds', usernameVariable: 'DH_USER', passwordVariable: 'DH_PASS')]) {
          sh 'echo "$DH_PASS" | docker login -u "$DH_USER" --password-stdin'
          sh 'docker push $REPO/minibank-backend:$TAG'
          sh 'docker push $REPO/minibank-frontend:$TAG'
        }
      }
    }

    stage('Deploy') {
      steps {
        withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
          sh '''
            helm upgrade --install minibank helm/minibank \
              --namespace minibank --create-namespace \
              --set image.user=$REPO --set image.tag=$TAG \
              --wait --timeout 3m
            helm history minibank -n minibank
          '''
        }
      }
    }
  }

  post {
    success { echo "Deployed tag ${env.TAG}. Open http://<node-ip>:30081" }
    failure { echo 'A stage failed: nothing after it ran.' }
  }
}
