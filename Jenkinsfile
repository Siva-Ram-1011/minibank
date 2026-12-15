// // CI/CD for MiniBank: Build -> Scan -> Push -> Deploy (Helm)
// // Needs 2 Jenkins credentials: 'dockerhub-creds' (username + access token) and 'kubeconfig' (secret file)
// pipeline {
//   agent any

//   stages {
//     stage('Build') {
//       steps {
//         withCredentials([usernamePassword(credentialsId: 'dockerhub-creds', usernameVariable: 'DH_USER', passwordVariable: 'DH_PASS')]) {
//           script {
//             env.REPO = env.DH_USER
//             env.TAG  = env.GIT_COMMIT ? env.GIT_COMMIT.take(7) : env.BUILD_NUMBER   // immutable tag = commit
//           }
//         }
//         sh 'docker build -t $REPO/minibank-backend:$TAG --build-arg VERSION=$TAG backend'
//         sh 'docker build -t $REPO/minibank-frontend:$TAG frontend'
//       }
//     }

//     stage('Scan') {
//       steps {
//         sh '''
//           for img in minibank-backend minibank-frontend; do
//             docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:0.58.1 \
//               image --severity CRITICAL --ignore-unfixed --exit-code 1 $REPO/$img:$TAG
//           done
//         '''
//       }
//     }

//     stage('Push') {
//       steps {
//         withCredentials([usernamePassword(credentialsId: 'dockerhub-creds', usernameVariable: 'DH_USER', passwordVariable: 'DH_PASS')]) {
//           sh 'echo "$DH_PASS" | docker login -u "$DH_USER" --password-stdin'
//           sh 'docker push $REPO/minibank-backend:$TAG'
//           sh 'docker push $REPO/minibank-frontend:$TAG'
//         }
//       }
//     }

//     stage('Deploy') {
//       steps {
//         withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
//           sh '''
//             helm upgrade --install minibank helm/minibank \
//               --namespace minibank --create-namespace \
//               --set image.user=$REPO --set image.tag=$TAG \
//               --wait --timeout 3m
//             helm history minibank -n minibank
//           '''
//         }
//       }
//     }
//   }

//   post {
//     success { echo "Deployed tag ${env.TAG}. Open http://<node-ip>:30081" }
//     failure { echo 'A stage failed: nothing after it ran.' }
//   }
// }
pipeline {
  agent any

  triggers { pollSCM('* * * * *') }

  environment {
    AWS_DEFAULT_REGION    = 'us-east-1'
    CLUSTER               = 'bank-trainer'
    NAMESPACE             = 'minibank'
    AWS_ACCESS_KEY_ID     = credentials('aws-key')
    AWS_SECRET_ACCESS_KEY = credentials('aws-secret')
  }

  stages {
    stage('Version') {
      steps {
        script {
          env.TAG = sh(script: 'git rev-parse --short HEAD', returnStdout: true).trim()
          def acct = sh(script: 'aws sts get-caller-identity --query Account --output text', returnStdout: true).trim()
          env.ECR = "${acct}.dkr.ecr.${env.AWS_DEFAULT_REGION}.amazonaws.com"
        }
        echo "Building tag ${env.TAG} for ${env.ECR}"
      }
    }

    stage('Build') {
      steps {
        sh 'docker build -t $ECR/minibank-backend:$TAG backend'
        sh 'docker build -t $ECR/minibank-frontend:$TAG frontend'
      }
    }

    stage('Security scan') {
      steps {
        sh 'docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:latest image --severity CRITICAL --exit-code 0 $ECR/minibank-backend:$TAG'
      }
    }

    stage('Push to ECR') {
      steps {
        sh 'aws ecr get-login-password | docker login --username AWS --password-stdin $ECR'
        sh 'docker push $ECR/minibank-backend:$TAG'
        sh 'docker push $ECR/minibank-frontend:$TAG'
      }
    }

    stage('Deploy to EKS') {
      steps {
        sh '''
          export KUBECONFIG=$WORKSPACE/kubeconfig
          aws eks update-kubeconfig --name $CLUSTER
          for app in backend frontend; do
            kubectl -n $NAMESPACE set image deploy/$app "*=$ECR/minibank-$app:$TAG"
            kubectl -n $NAMESPACE rollout status deploy/$app --timeout=180s
          done
        '''
      }
    }
  }

  post {
    always { sh 'rm -f $WORKSPACE/kubeconfig' }
  }
}
