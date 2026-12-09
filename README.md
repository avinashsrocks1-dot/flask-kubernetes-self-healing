# Flask Application Deployment and Self-Healing on Kubernetes

![Python](https://img.shields.io/badge/Python-3.13-blue)
![Flask](https://img.shields.io/badge/Flask-3.1-black)
![Docker](https://img.shields.io/badge/Docker-Containerization-blue)
![Kubernetes](https://img.shields.io/badge/Kubernetes-1.34-326CE5)
![Kind](https://img.shields.io/badge/Cluster-Kind-blue)

A hands-on DevOps portfolio project demonstrating how to containerize a Python Flask application, deploy it on Kubernetes, expose it through a Service, monitor application health and demonstrate Kubernetes self-healing.

## 1. Project Overview

This project deploys a simple Flask web application inside Docker containers and orchestrates those containers using a local Kubernetes cluster created with Kind.

The application runs with two replicas managed by a Kubernetes Deployment. A Kubernetes Service provides stable access to the application pods.

Readiness and liveness probes monitor application health. The project demonstrates two recovery behaviours:

1. **Pod replacement:** When a pod is manually deleted, the Deployment controller creates a replacement to maintain the desired replica count.
2. **Container restart:** When a liveness probe repeatedly fails, the kubelet restarts the affected container.

The project is designed to demonstrate practical Docker and Kubernetes fundamentals in a local development environment.

## 2. Project Objectives

- Develop and containerize a Python Flask application.
- Build a Docker image and make it available inside a Kind cluster.
- Deploy the application using Kubernetes manifests.
- Maintain two application replicas.
- Expose the application through a Kubernetes NodePort Service.
- Configure readiness and liveness probes.
- Demonstrate pod replacement and container restart behaviour.
- Configure CPU and memory requests and limits.
- Document deployment, validation and troubleshooting procedures.

## 3. Technology Stack

| Technology | Role in this project |
|---|---|
| Python 3.13 | Application programming language |
| Flask 3.1 | Web application framework |
| Docker Engine | Builds and runs container images |
| Kubernetes 1.34 | Container orchestration |
| Kind 0.30 | Creates a local Kubernetes cluster |
| kubectl 1.34 | Manages Kubernetes resources |
| Ubuntu 24.04 / WSL2 | Linux development environment |
| Git and GitHub | Source control and project hosting |

## 4. Architecture

### Visual overview

The infographic below summarizes the application deployment path and the Kubernetes self-healing concept.

![Project 1 Canva-style architecture infographic](docs/images/project-1-architecture.png)

### Kubernetes deployment architecture

This diagram shows how requests reach the Flask pods inside the local Kind cluster, and how the Deployment and ReplicaSet maintain the two replicas.

```mermaid
flowchart TB
    User["User / curl client"]
    PF["kubectl port-forward<br/>localhost:5000 → Service:5000"]
    SVC["Kubernetes Service<br/>flask-k8s-service<br/>NodePort: 30050"]
    DEP["Deployment<br/>flask-k8s-deployment<br/>replicas: 2"]
    RS["ReplicaSet"]
    P1["Pod 1<br/>Flask container :5000"]
    P2["Pod 2<br/>Flask container :5000"]
    APP["Flask endpoints<br/>/  |  /health  |  /health-fail"]

    User --> PF --> SVC
    DEP --> RS
    RS --> P1
    RS --> P2
    SVC --> P1
    SVC --> P2
    P1 --> APP
    P2 --> APP

    subgraph Kind["Local Kind Kubernetes cluster"]
        SVC
        DEP
        RS
        P1
        P2
        APP
    end
```

Editable source: [`diagrams/architecture.mmd`](diagrams/architecture.mmd)

### Self-healing workflow

The workflow below distinguishes pod replacement by the ReplicaSet from container restarts triggered by repeated liveness-probe failures.

```mermaid
flowchart TD
    Start["Deployment declares desired replicas = 2"]
    RS["ReplicaSet observes actual Pod count"]
    Check{"Are 2 Pods available?"}
    Stable["Desired state maintained"]
    Delete["One Pod is manually deleted"]
    Low["Actual Pod count falls below 2"]
    Replace["ReplicaSet creates replacement Pod"]
    Ready["Replacement starts and passes readiness"]
    Probe["Liveness probe checks /health"]
    Healthy{"Does liveness check return HTTP 200?"}
    Continue["Container continues running"]
    Fail["Repeated liveness failures"]
    Restart["Kubelet restarts affected container"]
    Recheck["Liveness checks resume"]

    Start --> RS --> Check
    Check -->|Yes| Stable
    Check -->|No| Replace
    Delete --> Low --> RS
    Replace --> Ready --> RS
    Stable --> Probe
    Probe --> Healthy
    Healthy -->|Yes| Continue
    Healthy -->|No| Fail --> Restart --> Recheck --> Probe
```

Editable source: [`diagrams/self-healing-flow.mmd`](diagrams/self-healing-flow.mmd)

### Request flow

1. The user sends an HTTP request using curl.
2. `kubectl port-forward` forwards the local connection to the Kubernetes Service.
3. The Service selects pods using the application label.
4. Traffic is directed to an available application pod.
5. The Flask application processes the request and returns JSON.

### Control and health flow

- The Deployment specifies the desired number of replicas.
- The ReplicaSet maintains the required pod count.
- The kubelet runs container health probes.
- Kubernetes restarts a container when its liveness probe repeatedly fails.

## 5. Repository Structure

```text
flask-kubernetes-self-healing/
├── app.py
├── Dockerfile
├── requirements.txt
├── deployment.yaml
├── service.yaml
├── .gitignore
├── README.md
├── docs/
│   ├── architecture.md
│   ├── step-by-step-guide.md
│   ├── technical-explanation.md
│   ├── troubleshooting.md
│   └── interview-presentation.md
└── diagrams/
    ├── architecture.mmd
    └── self-healing-flow.mmd
```

## 6. Application Endpoints

The Flask application exposes three endpoints.

| Endpoint | Purpose | Expected HTTP status |
|---|---|---|
| `/` | Returns application information | 200 |
| `/health` | Returns healthy status | 200 |
| `/health-fail` | Simulates an unhealthy application response | 500 |

Example successful health-check response:

```json
{
  "status": "healthy"
}
```

The `/health-fail` endpoint is intentionally included for a controlled liveness-probe demonstration. It is a test endpoint and should not be used as the normal production health check.

## 7. Kubernetes Configuration

### Deployment

| Setting | Configuration |
|---|---|
| Deployment name | flask-k8s-deployment |
| Desired replicas | 2 |
| Container name | flask-container |
| Image | flask-k8s-demo:v2 |
| Image pull policy | IfNotPresent |
| Container port | 5000 |

### Readiness probe

- HTTP endpoint: `/health`
- Initial delay: 5 seconds
- Probe period: 5 seconds

The readiness probe determines whether a pod is ready to receive Service traffic. An unready pod is removed from the Service's ready endpoints.

### Liveness probe

- HTTP endpoint: `/health`
- Initial delay: 15 seconds
- Probe period: 10 seconds

The liveness probe checks whether the container should continue running. Repeated failures cause Kubernetes to restart the container, subject to the configured failure threshold.

### Resource requests and limits

| Resource | Request | Limit |
|---|---:|---:|
| CPU | 100m | 300m |
| Memory | 96Mi | 192Mi |

Requests influence scheduling. Limits constrain resource consumption.

### Service

| Setting | Configuration |
|---|---|
| Service name | flask-k8s-service |
| Type | NodePort |
| Service port | 5000 |
| Target port | 5000 |
| NodePort | 30050 |

The project uses kubectl port-forward for reliable local access. The NodePort configuration is retained in the Service manifest.

## 8. Prerequisites

The development environment used for this project:

- Windows 10 with WSL2
- Ubuntu 24.04
- Docker Engine running inside Ubuntu
- kubectl
- Kind

Verify the tools:

```bash
docker version
docker ps
kubectl version --client
kind version
```

## 9. Build and Deploy

All commands below assume the terminal is running in the project directory.

### Step 1: Navigate to the project

```bash
cd /mnt/d/DevOps-Projects/project-1-flask-kubernetes
```

### Step 2: Build the Docker image

```bash
docker build -t flask-k8s-demo:v2 .
```

Verify:

```bash
docker images
```

### Step 3: Create the Kind cluster

Skip this step if the cluster already exists.

```bash
kind create cluster --name devops-project --image kindest/node:v1.34.0
```

Verify:

```bash
kubectl get nodes
```

### Step 4: Load the image into Kind

Kind uses its own container nodes. Loading the locally built image makes it available to the cluster.

```bash
kind load docker-image flask-k8s-demo:v2 --name devops-project
```

### Step 5: Apply Kubernetes manifests

```bash
kubectl apply -f deployment.yaml
kubectl apply -f service.yaml
```

### Step 6: Verify deployment

```bash
kubectl get deployments
kubectl get replicasets
kubectl get pods -o wide
kubectl get services
kubectl rollout status deployment/flask-k8s-deployment
```

Expected Deployment state:

```text
NAME                   READY   UP-TO-DATE   AVAILABLE
flask-k8s-deployment   2/2     2            2
```

Both application replicas should become Ready.

## 10. Access and Test the Application

Start port forwarding in one terminal:

```bash
kubectl port-forward service/flask-k8s-service 5000:5000
```

Keep this process running.

Open another Ubuntu terminal and execute:

### Test the home endpoint

```bash
curl http://localhost:5000/
```

Expected response:

```json
{
  "application": "Flask Kubernetes Demo",
  "message": "Hello! Welcome to Project 1.",
  "status": "Running"
}
```

### Test the health endpoint

```bash
curl http://localhost:5000/health
```

Expected response:

```json
{
  "status": "healthy"
}
```

## 11. Self-Healing Demonstrations

### Demonstration A: Automatic pod replacement

First, list the pods:

```bash
kubectl get pods
```

Delete one application pod using its actual name:

```bash
kubectl delete pod <actual-pod-name>
```

Watch the pod state:

```bash
kubectl get pods -w
```

The Deployment controller detects that the actual number of replicas is below the desired count of two. The ReplicaSet creates a replacement pod.

Verify:

```bash
kubectl get deployments
kubectl get pods
```

Expected result: two Ready application pods.

### Demonstration B: Container restart after liveness failure

The application has a `/health-fail` endpoint that returns HTTP 500.

For this controlled test only:

1. Back up the current deployment manifest.
2. Temporarily change the liveness probe path from `/health` to `/health-fail`.
3. Apply the modified deployment.
4. Observe pod restart counts.
5. Restore the liveness probe path to `/health`.
6. Apply the restored deployment and verify healthy pods.

Back up the manifest:

```bash
cp deployment.yaml deployment.yaml.backup
```

After changing the liveness path, apply:

```bash
kubectl apply -f deployment.yaml
```

Observe:

```bash
kubectl get pods -w
```

Inspect restart counts and events:

```bash
kubectl get pods
kubectl describe pod <actual-pod-name>
```

Restore the original configuration:

```bash
cp deployment.yaml.backup deployment.yaml
kubectl apply -f deployment.yaml
kubectl rollout status deployment/flask-k8s-deployment
kubectl get pods
```

The normal liveness probe must remain configured to use `/health`.

## 12. Useful Kubernetes Commands

| Command | Purpose |
|---|---|
| `kubectl get all` | Lists common Kubernetes resources |
| `kubectl get pods -o wide` | Shows pod status and node placement |
| `kubectl get deployments` | Displays Deployment status |
| `kubectl get replicasets` | Displays ReplicaSets |
| `kubectl get services` | Displays Services |
| `kubectl describe pod <name>` | Inspects pod details and events |
| `kubectl logs <pod-name>` | Reads container logs |
| `kubectl get events --sort-by=.metadata.creationTimestamp` | Reviews cluster events |
| `kubectl rollout status deployment/flask-k8s-deployment` | Checks rollout completion |

## 13. Troubleshooting

Common issues encountered during development include:

- Docker CLI cannot connect to the Docker daemon.
- Kind cannot load an image that is not available locally.
- Pods remain in ImagePullBackOff or CrashLoopBackOff.
- Application access fails because port-forward is not running.
- Readiness or liveness probes fail because the configured endpoint returns an unsuccessful response.

See [Troubleshooting Guide](docs/troubleshooting.md) for diagnostic commands and solutions.

## 14. Key Learning Outcomes

This project demonstrates practical understanding of:

1. Building Docker images for Python applications.
2. Running a local Kubernetes cluster using Kind.
3. Deploying applications through Kubernetes manifests.
4. Maintaining replicas using Deployments and ReplicaSets.
5. Exposing applications through Services.
6. Understanding readiness and liveness probes.
7. Demonstrating pod replacement and container restarts.
8. Setting CPU and memory requests and limits.
9. Diagnosing application and Kubernetes issues.
10. Managing project source code using Git and GitHub.

## 15. Limitations and Future Enhancements

This is a local learning and portfolio project, not a production-grade deployment.

Current scope:
- Single-node Kind cluster.
- Local Docker image.
- Two Flask replicas.
- Basic HTTP health checks.
- Manual deployment using kubectl.
- Local access through port-forward.

Potential enhancements:
- GitHub Actions CI/CD pipeline.
- Automated unit and integration tests.
- Container image vulnerability scanning.
- Container registry integration.
- Helm charts.
- Prometheus and Grafana monitoring.
- Centralized logging.
- Deployment to AWS EKS or Azure AKS.

## 16. Detailed Documentation

- [Architecture](docs/architecture.md)
- [Step-by-step deployment guide](docs/step-by-step-guide.md)
- [Technical explanation](docs/technical-explanation.md)
- [Troubleshooting guide](docs/troubleshooting.md)
- [Interview presentation and questions](docs/interview-presentation.md)

---

**Project:** Flask Application Deployment and Self-Healing on Kubernetes
**Environment:** Ubuntu WSL2, Docker Engine and Kind
**Container image:** `flask-k8s-demo:v2`
