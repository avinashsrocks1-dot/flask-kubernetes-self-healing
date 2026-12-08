# Step-by-Step Guide: Flask Application Deployment and Self-Healing on Kubernetes

## 1. Purpose

This guide documents how the Flask application is packaged, deployed and tested on a local Kubernetes cluster created with Kind. It also explains the two recovery demonstrations performed in this project:

1. Deleting a Pod and observing its replacement.
2. Making the liveness probe fail and observing Kubernetes restart the application container.

> **Important:** The commands in this document are reference instructions. They are not commands you need to run again now. Your existing cluster and application deployment have already been created and verified.

## 2. Verified Project Environment

| Component | Verified configuration |
|---|---|
| Host operating system | Windows 10 |
| Linux environment | Ubuntu 24.04.5 LTS |
| Linux integration | WSL 2 |
| Docker Engine | 29.1.3 |
| kubectl | 1.34.13 |
| Kind | 0.30.0 |
| Kubernetes node version | v1.34.0 |
| Kind cluster | `devops-project` |
| Kubernetes context | `kind-devops-project` |
| Application image | `flask-k8s-demo:v2` |
| Deployment | `flask-k8s-deployment` |
| Desired replicas | 2 |
| Service | `flask-k8s-service` |
| Service type | NodePort |
| Application port | 5000 |
| Configured NodePort | 30050 |

The project directory is:

- Windows: `D:\DevOps-Projects\project-1-flask-kubernetes`
- Ubuntu/WSL: `/mnt/d/DevOps-Projects/project-1-flask-kubernetes`

## 3. Application Endpoints

The Flask application exposes the following routes:

| Route | Expected HTTP status | Purpose |
|---|---:|---|
| `/` | 200 | Returns application information |
| `/health` | 200 | Returns a healthy status |
| `/health-fail` | 500 | Deliberately returns an unhealthy response for the liveness test |

The application listens on `0.0.0.0:5000` inside the container. Binding to `0.0.0.0` allows connections through the container network.

`/health-fail` is a demonstration endpoint. It should not be used as the normal health-check path.

## 4. Understand the Kubernetes Manifests

### 4.1 Deployment

`deployment.yaml` declares a Deployment named `flask-k8s-deployment`.

Important settings:

- Desired replicas: 2.
- Pod label: `app: flask-k8s-demo`.
- Container name: `flask-container`.
- Image: `flask-k8s-demo:v2`.
- Container port: 5000.
- Readiness probe path: `/health`.
- Liveness probe path: `/health`.
- CPU request: 100m; CPU limit: 300m.
- Memory request: 96Mi; memory limit: 192Mi.
- Image pull policy: `IfNotPresent`.

The Deployment manages a ReplicaSet. The ReplicaSet works to maintain the desired number of Pods.

### 4.2 Service

`service.yaml` declares a Service named `flask-k8s-service`.

| Setting | Value |
|---|---|
| Type | NodePort |
| Selector | `app: flask-k8s-demo` |
| Service port | 5000 |
| Target port | 5000 |
| NodePort | 30050 |

The Service selector must match the Pod template label. The Service provides a stable endpoint for the changing set of Pod IP addresses.

The NodePort is configured in Kubernetes. In this project, host-side application access was demonstrated using `kubectl port-forward`; do not assume that NodePort 30050 is reachable from Windows unless Kind has been configured with the required host port mapping.

## 5. Verify the Environment

These commands are useful when reproducing the project or diagnosing the environment:

```bash
docker --version
docker info
kubectl version --client
kind version
kind get clusters
kubectl config current-context
kubectl get nodes
```

Expected cluster name: `devops-project`.

Expected Kubernetes context: `kind-devops-project`.

The node should report `Ready`.

## 6. Build the Docker Image

From the project directory:

```bash
cd /mnt/d/DevOps-Projects/project-1-flask-kubernetes
docker build -t flask-k8s-demo:v2 .
docker images flask-k8s-demo
```

The Dockerfile builds an image containing the Python runtime, the dependencies from `requirements.txt`, and `app.py`.

If the image is rebuilt after application changes, load the updated image into Kind again before expecting the cluster to use it.

## 7. Create or Reuse the Kind Cluster

First check whether the cluster already exists:

```bash
kind get clusters
```

If `devops-project` is listed, reuse it. Do not run the create command again.

Only if the cluster does not exist, create it:

```bash
kind create cluster --name devops-project --image kindest/node:v1.34.0
```

Verify:

```bash
kubectl config current-context
kubectl get nodes
```

An error saying that nodes already exist for a cluster named `devops-project` means the cluster name is already in use. Check `kind get clusters` rather than attempting to create a duplicate cluster.

## 8. Load the Image into Kind

A Docker image built in the local Docker Engine is not automatically available inside the Kind node. Load it with:

```bash
kind load docker-image flask-k8s-demo:v2 --name devops-project
```

To inspect images inside the Kind control-plane node:

```bash
docker exec devops-project-control-plane crictl images
```

Confirm that `flask-k8s-demo:v2` appears.

The Deployment's `imagePullPolicy: IfNotPresent` allows the node to use the image already loaded locally.

## 9. Apply the Kubernetes Manifests

Apply the Deployment and Service:

```bash
kubectl apply -f deployment.yaml
kubectl apply -f service.yaml
```

Check the rollout:

```bash
kubectl rollout status deployment/flask-k8s-deployment
```

Inspect the resources:

```bash
kubectl get deployments
kubectl get replicasets
kubectl get pods -o wide
kubectl get services
```

The expected steady state is two Ready application Pods and a Deployment showing `2/2` replicas available.

If `kubectl apply` reports `unchanged`, Kubernetes already has the same declared configuration. This is not an error.

## 10. Verify the Service and Its Endpoints

Inspect the Service:

```bash
kubectl describe service flask-k8s-service
```

Inspect labels:

```bash
kubectl get pods --show-labels
```

Inspect EndpointSlices (the modern replacement for the older Endpoints API):

```bash
kubectl get endpointslices \
  -l kubernetes.io/service-name=flask-k8s-service
```

The Service selector `app=flask-k8s-demo` should match the application Pod labels. Ready Pods should appear as Service endpoints.

## 11. Access the Application

In one Ubuntu terminal, start port forwarding:

```bash
kubectl port-forward service/flask-k8s-service 5000:5000
```

Leave that terminal running while testing. In a second terminal, run:

```bash
curl -i http://localhost:5000/
curl -i http://localhost:5000/health
curl -i http://localhost:5000/health-fail
```

Expected status codes:

- `/`: HTTP 200.
- `/health`: HTTP 200.
- `/health-fail`: HTTP 500.

Stop port forwarding with `Ctrl+C` when finished.

Port forwarding is the access method verified for this project. The Service is configured as NodePort, but a Kind host port mapping was not verified as part of this implementation.

## 12. Demonstration A: Pod Replacement

This test demonstrates the Deployment's desired-state reconciliation through its ReplicaSet.

1. List the Pods:

   ```bash
   kubectl get pods
   ```

2. Select one application Pod and delete it using its actual name:

   ```bash
   kubectl delete pod <actual-pod-name>
   ```

3. Watch the Pods:

   ```bash
   kubectl get pods -w
   ```

4. Stop watching with `Ctrl+C`, then verify:

   ```bash
   kubectl get deployments
   kubectl get pods
   ```

Expected behaviour:

- The number of existing Pods temporarily falls below the desired count.
- The ReplicaSet creates a replacement Pod.
- The replacement Pod starts and passes its readiness check.
- The Deployment returns to two Ready replicas.

**What this proves:** Kubernetes replaces a deleted Pod to maintain the desired replica count. This is different from a liveness-probe-triggered container restart.

## 13. Demonstration B: Liveness-Probe Container Restart

The normal liveness probe calls `/health`, which returns HTTP 200. The failure demonstration temporarily changes only the liveness path to `/health-fail`, which returns HTTP 500.

### 13.1 Record the initial state

```bash
kubectl get pods
```

Record the current `RESTARTS` values.

### 13.2 Change the liveness path

Open the manifest:

```bash
nano deployment.yaml
```

In the `livenessProbe` section only, temporarily change:

```yaml
path: /health
```

to:

```yaml
path: /health-fail
```

Do not change the readiness probe. It must continue to use `/health`.

Save with `Ctrl+O`, press Enter, then exit with `Ctrl+X`.

### 13.3 Apply and observe

```bash
kubectl apply -f deployment.yaml
kubectl get pods -w
```

The liveness probe receives HTTP 500 responses. With the configured period and Kubernetes' default failure threshold, repeated failures cause Kubernetes to restart the affected container. The precise time and which replica is observed first can vary.

Stop watching with `Ctrl+C`. Inspect restart counts and events:

```bash
kubectl get pods
kubectl describe pod <actual-pod-name>
```

Look for liveness-probe failures and container restart information in the Pod description and events.

### 13.4 Restore the normal configuration

This step is mandatory.

Open the manifest again:

```bash
nano deployment.yaml
```

Under `livenessProbe`, restore:

```yaml
path: /health
```

Make sure the readiness probe also remains:

```yaml
path: /health
```

Save the file, then apply the restored configuration:

```bash
kubectl apply -f deployment.yaml
kubectl rollout status deployment/flask-k8s-deployment
kubectl get deployments
kubectl get pods
```

The expected final state is two Ready replicas. The `RESTARTS` count may remain above zero because it records previous container restarts; restoring the probe does not erase that history.

**Never leave the liveness probe pointed at `/health-fail`.**

## 14. Useful Operational Commands

| Task | Command |
|---|---|
| List Pods | `kubectl get pods` |
| Watch Pods | `kubectl get pods -w` |
| List Deployments | `kubectl get deployments` |
| List ReplicaSets | `kubectl get replicasets` |
| List Services | `kubectl get services` |
| Describe a Pod | `kubectl describe pod <pod-name>` |
| View Pod logs | `kubectl logs <pod-name>` |
| View Deployment | `kubectl describe deployment flask-k8s-deployment` |
| Check rollout | `kubectl rollout status deployment/flask-k8s-deployment` |
| View events | `kubectl get events --sort-by=.metadata.creationTimestamp` |
| Inspect EndpointSlices | `kubectl get endpointslices -l kubernetes.io/service-name=flask-k8s-service` |

## 15. Cleanup

Stop any active port-forward process with `Ctrl+C`.

To remove only the application resources while retaining the Kind cluster:

```bash
kubectl delete -f service.yaml
kubectl delete -f deployment.yaml
```

To delete the entire local Kind cluster, only when you intentionally want to remove it:

```bash
kind delete cluster --name devops-project
```

Deleting the cluster removes its Kubernetes workloads and local cluster state. It does not delete the project source files in the project directory.

## 16. Project Scope and Limitations

This is a local learning and portfolio project, not a production Kubernetes platform.

Implemented and demonstrated:

- Flask application with HTTP endpoints.
- Docker image build.
- Local Kubernetes cluster using Kind.
- Kubernetes Deployment with two replicas.
- NodePort Service configuration.
- Readiness and liveness probes.
- Pod replacement after manual deletion.
- Container restart following liveness-probe failures.
- Basic inspection using kubectl, logs and events.

Not implemented in this project:

- Managed cloud Kubernetes such as EKS, AKS or GKE.
- CI/CD pipeline.
- Remote container registry workflow.
- Production monitoring, alerting or centralized logging.
- Persistent database or storage.
- Helm packaging or production security hardening.

## 17. Final Validation Checklist

- [ ] Docker Engine is running.
- [ ] Kind cluster `devops-project` exists.
- [ ] Kubernetes node is Ready.
- [ ] Image `flask-k8s-demo:v2` is available in the Kind node.
- [ ] Deployment has two Ready replicas.
- [ ] Service exists and has Ready Pod endpoints.
- [ ] `/` returns HTTP 200.
- [ ] `/health` returns HTTP 200.
- [ ] `/health-fail` returns HTTP 500.
- [ ] Manual Pod deletion and replacement have been demonstrated.
- [ ] Liveness-probe failure and container restart have been demonstrated.
- [ ] Liveness probe has been restored to `/health`.
- [ ] Final Deployment has two Ready replicas.
