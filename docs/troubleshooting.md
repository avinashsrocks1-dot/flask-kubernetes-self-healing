# Troubleshooting Guide: Flask Application on Kubernetes

## 1. Purpose

This guide covers common problems that may occur while running the Flask Kubernetes project with Docker Engine, Kind and kubectl in Ubuntu on WSL 2.

The commands below are diagnostic or corrective examples. Run them only when the matching problem occurs.

## 2. Docker Engine Is Not Responding

### Symptoms

- `docker info` shows a client section but cannot connect to the server.
- Docker commands report that the daemon is unavailable.

### Diagnosis

```bash
docker --version
docker info
```

The Docker client version alone does not prove that the Docker Engine is running. The `Server` section in `docker info` should be present.

### Resolution

Check the Docker Engine service:

```bash
sudo systemctl status docker
```

If the service is stopped and systemd is available:

```bash
sudo systemctl start docker
```

Then retry:

```bash
docker info
docker ps
```

If systemd is not enabled in the WSL distribution, use the service-management method configured for that WSL installation rather than assuming `systemctl` is available.

## 3. Kind Cluster Already Exists

### Symptom

```text
ERROR: failed to create cluster: node(s) already exist for a cluster with the name "devops-project"
```

### Explanation

A Kind cluster with that name already exists. This is not evidence that the cluster is broken.

### Resolution

```bash
kind get clusters
kubectl config current-context
kubectl get nodes
```

If `devops-project` exists and its node is Ready, reuse it. Do not repeatedly run `kind create cluster`.

Only delete and recreate a cluster when you intentionally want to discard its cluster state.

## 4. Kubernetes Context Points to the Wrong Cluster

### Symptoms

- `kubectl get nodes` shows an unexpected cluster.
- kubectl cannot connect to the expected API server.

### Diagnosis

```bash
kubectl config get-contexts
kubectl config current-context
```

### Resolution

For this project, select the Kind context:

```bash
kubectl config use-context kind-devops-project
```

Then verify:

```bash
kubectl get nodes
```

Expected context: `kind-devops-project`.

## 5. ImagePullBackOff or ErrImageNeverPull

### Symptoms

A Pod does not start and its status shows `ImagePullBackOff` or `ErrImageNeverPull`.

### Common causes

- The image tag in `deployment.yaml` does not match the local image tag.
- The image has not been loaded into the Kind node.
- The image name or tag is incorrect.

### Diagnosis

```bash
docker images flask-k8s-demo
kubectl describe pod <pod-name>
docker exec devops-project-control-plane crictl images
```

### Resolution

Build the expected image if the source has changed:

```bash
docker build -t flask-k8s-demo:v2 .
```

Load it into the existing Kind cluster:

```bash
kind load docker-image flask-k8s-demo:v2 --name devops-project
```

Confirm that `deployment.yaml` refers to `flask-k8s-demo:v2` and uses `imagePullPolicy: IfNotPresent`.

## 6. Pod Is Pending

### Symptoms

A Pod remains in `Pending`.

### Diagnosis

```bash
kubectl get pods
kubectl describe pod <pod-name>
kubectl get events --sort-by=.metadata.creationTimestamp
```

Check the Events section for scheduling errors such as insufficient CPU or memory.

### Possible resolution

This laptop's WSL environment has limited memory available to Docker. Avoid increasing replica counts or resource requests unnecessarily. Compare the Pod's requested resources with the capacity available to the Kind node before changing limits or requests.

Do not remove resource limits blindly; first understand the scheduling or runtime event.

## 7. CrashLoopBackOff or Repeated Container Restarts

### Symptoms

- Pod status shows `CrashLoopBackOff`.
- The `RESTARTS` count increases.

### Diagnosis

```bash
kubectl get pods
kubectl describe pod <pod-name>
kubectl logs <pod-name>
kubectl logs <pod-name> --previous
```

`--previous` retrieves logs from the previous terminated container instance when available.

### Common causes

- Application process exits.
- Python dependency or startup error.
- Incorrect container command.
- Liveness probe repeatedly fails.
- Application listens on a different port from the configured probe.

Check that Flask starts successfully and listens on `0.0.0.0:5000`.

For this project, the normal liveness and readiness paths should both be `/health`.

## 8. Liveness Probe Fails

### Symptoms

- Pod events report liveness-probe failures.
- Container restart counts increase.

### Diagnosis

```bash
kubectl describe pod <pod-name>
kubectl get pods
```

Review the `Liveness` configuration and recent Events.

### Resolution

Inspect `deployment.yaml`. The normal liveness probe should use:

```yaml
livenessProbe:
  httpGet:
    path: /health
    port: 5000
```

The `/health` endpoint should return HTTP 200.

The `/health-fail` endpoint deliberately returns HTTP 500 and is intended only for the controlled demonstration. Restore `/health` after that test:

```bash
kubectl apply -f deployment.yaml
kubectl rollout status deployment/flask-k8s-deployment
```

## 9. Pod Is Running but Not Ready

### Symptoms

- Pod status is `Running`.
- The `READY` column shows `0/1`.
- The Service may not route traffic to that Pod.

### Diagnosis

```bash
kubectl describe pod <pod-name>
kubectl logs <pod-name>
```

Check the readiness probe path, port and failure events.

### Resolution

For this project, the readiness probe should call `/health` on port `5000`. Confirm that the application returns HTTP 200 from that route.

Readiness controls whether a Pod is considered ready to receive Service traffic. It does not itself restart the container.

## 10. Service Has No Endpoints

### Symptoms

The Service exists, but it has no ready backend endpoints.

### Diagnosis

```bash
kubectl describe service flask-k8s-service
kubectl get pods --show-labels
kubectl get endpointslices \
  -l kubernetes.io/service-name=flask-k8s-service
```

### Common cause

The Service selector does not match the labels on the Pod template.

### Resolution

The Service selector and Deployment Pod template label should both include:

```yaml
app: flask-k8s-demo
```

Also confirm that the application Pods are Ready.

## 11. Port-Forward Fails

### Symptoms

- `kubectl port-forward` exits with an error.
- `curl http://localhost:5000/` cannot connect.

### Diagnosis

Check the Pods and Service:

```bash
kubectl get pods
kubectl get service flask-k8s-service
kubectl get endpointslices \
  -l kubernetes.io/service-name=flask-k8s-service
```

### Resolution

Start port forwarding and leave the terminal open:

```bash
kubectl port-forward service/flask-k8s-service 5000:5000
```

Use a second terminal for curl:

```bash
curl -i http://localhost:5000/
```

If local port 5000 is already in use, choose another local port, for example:

```bash
kubectl port-forward service/flask-k8s-service 5001:5000
```

Then test `http://localhost:5001/`.

## 12. NodePort Is Configured but Not Reachable from Windows

### Explanation

The Service declares NodePort `30050`, but Kind does not automatically guarantee that every NodePort is published on the Windows host. Host access depends on the Kind node's port mappings and network setup.

### Diagnosis

```bash
kubectl get service flask-k8s-service
kubectl describe service flask-k8s-service
```

### Recommended access method for this project

Use the verified port-forward method:

```bash
kubectl port-forward service/flask-k8s-service 5000:5000
```

Do not describe NodePort host access as tested unless a working host port mapping has actually been configured and verified.

## 13. `kubectl apply` Reports `unchanged`

### Explanation

This means the live Kubernetes resource already matches the manifest being applied. It is not an error.

Verify the actual state:

```bash
kubectl get deployments
kubectl get pods
kubectl get services
```

## 14. Endpoint API Deprecation Warning

Newer Kubernetes versions may warn that the legacy `Endpoints` API is deprecated.

Instead of relying on:

```bash
kubectl get endpoints flask-k8s-service
```

Inspect EndpointSlices:

```bash
kubectl get endpointslices \
  -l kubernetes.io/service-name=flask-k8s-service
```

EndpointSlices are the modern API for representing Service backends.

## 15. General Diagnostic Sequence

When the application is not behaving as expected, inspect in this order:

```bash
kubectl get nodes
kubectl get deployments
kubectl get replicasets
kubectl get pods -o wide
kubectl get services
kubectl get endpointslices \
  -l kubernetes.io/service-name=flask-k8s-service
kubectl get events --sort-by=.metadata.creationTimestamp
```

Then inspect the affected Pod:

```bash
kubectl describe pod <pod-name>
kubectl logs <pod-name>
```

This sequence helps distinguish cluster, scheduling, image, application, probe and Service problems.

## 16. Known Project Constraints

- The cluster is local and runs with Kind.
- Docker Engine is running inside Ubuntu on WSL 2.
- The environment has limited memory; avoid unnecessary workloads.
- The application is intentionally simple and has no database.
- `/health-fail` is a test endpoint and must not be configured as the permanent liveness path.
- Port-forward is the verified local access method.
