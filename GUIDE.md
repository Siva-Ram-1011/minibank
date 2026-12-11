# MiniBank: one small 3-tier app, from Docker to CI/CD

```
Browser → [frontend: nginx + 1 HTML page] → [backend: Flask, 35 lines] → [db: PostgreSQL]
```

You take the **same app** through every topic:

| Part | Topic | What you do |
|---|---|---|
| 1 | Docker | Build the two images |
| 2 | Docker Compose | Run all 3 tiers with one command |
| 3 | Kubernetes | Deploy with plain YAML |
| 4 | Helm | Deploy the same app as a chart, upgrade, roll back |
| 5 | CI/CD | Jenkins builds, scans, pushes and deploys on every run |

**You need:** the Ubuntu VM with Docker, the kubeadm cluster, Jenkins from the earlier lab and a **Docker Hub** account (free).
**You don't need** a GitHub account: cloning a public repo needs no login.

```
minibank/
├── backend/      app.py, Dockerfile             → tier 2 (API)
├── frontend/     index.html, nginx.conf, Dockerfile → tier 1 (web)
├── compose.yaml  all 3 tiers for Docker Compose
├── k8s/          db.yaml, backend.yaml, frontend.yaml
├── helm/minibank Helm chart (same objects, with values)
└── Jenkinsfile   CI/CD pipeline
```

---

## Part 0: Get the code (2 min)

```bash
cd ~
git clone https://github.com/techwithbhavya/minibank.git
cd minibank
ls
```
`git clone` downloads the project. You only need the repo URL; no account or login.

---

## Part 1: Docker: build the images (5 min)

```bash
export DH=<your-dockerhub-username>

docker build -t $DH/minibank-backend:v1 backend
docker build -t $DH/minibank-frontend:v1 frontend
docker images | grep minibank
```

**What happened**
- `export DH=...` saves your Docker Hub username in a variable, so you don't retype it.
- `docker build -t name:tag folder` builds an image from the `Dockerfile` in that folder.
- The **backend** Dockerfile installs Flask and the Postgres driver, copies `app.py` and runs it with gunicorn on port 5000 as a non-root user.
- The **frontend** Dockerfile starts from `nginx:alpine` and copies the web page plus `nginx.conf`. That config sends every `/api/...` request to `http://backend:5000`.

---

## Part 2: Docker Compose: run all 3 tiers (5 min)

```bash
docker compose up -d --build
docker compose ps
```
Open **http://localhost:8081**, add a payment, and it appears in the list.

```bash
docker compose logs backend
docker compose down          # stop (data stays in the dbdata volume)
```

**What happened**
- `compose.yaml` describes 3 **services**: `db` (Postgres), `backend` and `frontend`.
- Compose puts them on one network where **service names are hostnames**: the backend reaches `db:5432`, nginx reaches `backend:5000`.
- Only the frontend is published (`8081:80`). The DB and API are not reachable from outside, which is good security.
- The `dbdata` **volume** keeps the payments when containers are recreated.

---

## Part 3: Kubernetes with plain YAML (10 min)

**3.1 Push the images** so every node in the cluster can pull them:
```bash
docker login -u $DH
docker push $DH/minibank-backend:v1
docker push $DH/minibank-frontend:v1
```
> No Docker Hub account? Use the instructor's username for `DH` and skip the push: their images are public.

**3.2 Put your username in the manifests and deploy:**
```bash
sed -i "s/DOCKERHUB_USER/$DH/" k8s/backend.yaml k8s/frontend.yaml
kubectl create namespace minibank
kubectl apply -n minibank -f k8s/
kubectl get pods,svc,pvc -n minibank
```
Open **http://\<worker-ip\>:30081**

**What happened**

| File | Objects | Why |
|---|---|---|
| `db.yaml` | Secret, PVC, Deployment, Service `db` | Password kept in a Secret; data on a PersistentVolume |
| `backend.yaml` | Deployment (2 replicas), Service `backend` | Gets `DATABASE_URL` from the Secret; readiness probe on `/api/health` |
| `frontend.yaml` | Deployment (2 replicas), NodePort Service | Reachable from outside on port 30081 |

The Service names `db` and `backend` are the **same hostnames** the app used in Compose, so the code didn't change.

> PVC stuck in **Pending**? The cluster needs a StorageClass:
> `kubectl apply -f https://raw.githubusercontent.com/rancher/local-path-provisioner/v0.0.30/deploy/local-path-storage.yaml`
> `kubectl patch storageclass local-path -p '{"metadata":{"annotations":{"storageclass.kubernetes.io/is-default-class":"true"}}}'`

**Clean up before Helm** (Helm will create the same objects):
```bash
kubectl delete namespace minibank
```

---

## Part 4: Helm: the same app as a package (10 min)

```bash
helm install minibank helm/minibank -n minibank --create-namespace --set image.user=$DH
helm list -n minibank
kubectl get pods -n minibank
```

**What happened:** `helm/minibank/templates/` holds the same YAML as `k8s/`, but values like the image, tag, replicas and nodePort come from `values.yaml` (`{{ .Values.image.tag }}`). `--set` overrides a value without editing files.

**Upgrade** (scale the backend to 3):
```bash
helm upgrade minibank helm/minibank -n minibank --set image.user=$DH --set backend.replicas=3
kubectl get pods -n minibank
helm history minibank -n minibank
```

**Roll back** to revision 1:
```bash
helm rollback minibank 1 -n minibank
kubectl get pods -n minibank
```

---

## Part 5: CI/CD with Jenkins (15 min)

The `Jenkinsfile` does:
```
Build (tag = git commit) → Scan (Trivy, CRITICAL = fail) → Push (Docker Hub) → Deploy (helm upgrade --install)
```

**5.1 Give Jenkins `helm` and `kubectl`** (it already has `docker`):
```bash
docker exec -u root jenkins bash -c 'curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash'
docker exec -u root jenkins bash -c 'curl -fsSLo /usr/local/bin/kubectl https://dl.k8s.io/release/$(curl -fsSL https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl && chmod +x /usr/local/bin/kubectl'
docker exec jenkins helm version
docker exec jenkins kubectl version --client
```

**5.2 Make a kubeconfig Jenkins can use:**
```bash
sudo cp /etc/kubernetes/admin.conf ~/jenkins-kubeconfig && sudo chown $USER ~/jenkins-kubeconfig
grep server: ~/jenkins-kubeconfig       # must be the VM IP, NOT 127.0.0.1
```
(Jenkins runs inside a container, so "localhost" there means the container itself, not your VM.)

**5.3 Add 2 credentials:** Jenkins → **Manage Jenkins → Credentials → System → Global credentials → Add Credentials**

| ID | Kind | Value |
|---|---|---|
| `dockerhub-creds` | Username with password | Docker Hub username + an **access token** (Docker Hub → Account settings → Personal access tokens) |
| `kubeconfig` | Secret file | upload `~/jenkins-kubeconfig` |

**5.4 Create the job:** **New Item** → `minibank-cicd` → **Pipeline** → OK
- Definition: **Pipeline script from SCM** → SCM: **Git**
- Repository URL: `https://github.com/<INSTRUCTOR>/minibank.git`
- Branch: `*/main` · Script Path: `Jenkinsfile` → **Save** → **Build Now**

**5.5 Check:**
```bash
helm history minibank -n minibank       # a new revision, described with the new tag
kubectl get deploy backend -n minibank -o jsonpath='{.spec.template.spec.containers[0].image}'; echo
```
The browser footer shows **Backend version: \<commit\>**.

**What happened**
- **Build:** both images are tagged with the first 7 characters of the **Git commit**, so each version is unique and traceable.
- **Scan:** Trivy checks both images. A fixable CRITICAL CVE fails the build, and nothing is pushed or deployed.
- **Push:** Jenkins logs in to Docker Hub with the stored credential. The password is masked in logs.
- **Deploy:** `helm upgrade --install` creates or updates the release with the new tag and `--wait`s until the pods are ready.

---

## Troubleshooting
| Problem | Fix |
|---|---|
| Page loads but the list is empty or errors | `docker compose logs backend` / `kubectl logs deploy/backend -n minibank`: the DB may still be starting; wait 20 s |
| `ImagePullBackOff` | The image name is wrong or the repo is private: check `docker push` worked and the Docker Hub repo is **public** |
| PVC `Pending` | Install local-path-provisioner (Part 3 note) |
| Port 8081 busy (Compose) | Change `"8081:80"` in `compose.yaml` |
| Jenkins: `helm: not found` | Redo 5.1 |
| Jenkins Deploy: `connection refused` | The kubeconfig `server:` must be the VM IP (5.2) |
| Jenkins Push: `denied` | The `dockerhub-creds` token is wrong or expired |
| nginx frontend crash: `host not found in upstream "backend"` | The backend Service/container doesn't exist yet. Start the backend first, then restart the frontend |
