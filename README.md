# ECE Paris Final DevOps Project

Academic year 2026–2027. This minimal project demonstrates a Python addition script packaged with Docker and tested by a declarative Jenkins pipeline.

## Project architecture

The project has one application file, one container definition, one Jenkins pipeline, and one data file containing the laboratory cases:

```text
ece-paris-devops-project/
├── sum.py               # Two-argument Python addition program
├── Dockerfile           # Reproducible Python container definition
├── Jenkinsfile          # Declarative CI/CD pipeline
├── test_variables.txt   # Six input/expected-value cases
├── README.md            # Usage, Jenkins, validation, and evidence guide
└── .gitignore           # Local artefact and environment-file exclusions
```

The execution flow is:

```text
Pipeline from SCM
      │
      ├── Build  → docker build → local image
      ├── Run    → detached container → env.CONTAINER_ID
      ├── Test   → docker exec sum.py → tolerance-based PASS/FAIL
      ├── Deploy → optional Docker Hub login, tag, and push
      └── Post   → always stop and remove the test container
```

The Docker image is based exactly on `python:3.13.0-alpine3.20`. The Dockerfile copies `sum.py` into `/app`, sets `/app` as the working directory, and uses `tail -f /dev/null` as its default command so Jenkins can execute tests with `docker exec`.

## Files

- "sum.py" accepts exactly two arguments, converts them to float, prints their sum, and returns exit code 1 for invalid input.
- "Dockerfile" uses "python:3.13.0-alpine3.20", copies "sum.py" to "/app", and keeps the default container alive for Jenkins.
- "test_variables.txt" contains the six laboratory test cases.
- "Jenkinsfile" builds, runs, tests, and optionally publishes the image.
- ".gitignore" excludes local Python and macOS artefacts.

No third-party Python packages are required.

## Validated environment

The experimental Jenkins runs used:

- macOS;
- Homebrew for local tooling;
- Docker Desktop for the Docker daemon and CLI;
- Jenkins LTS 2.580.3; and
- a Pipeline from SCM using `agent any`.

### Docker PATH in Jenkins

Jenkins runs non-interactive processes and may not load the PATH from a user's shell startup files. Configure the Jenkins node or service environment so the Jenkins user can resolve both Homebrew and Docker Desktop. In **Manage Jenkins → System → Global properties → Environment variables**, use a `PATH+DOCKER` entry (or the equivalent PATH setting for the launchd/service configuration) containing the paths appropriate to the host:

```text
/opt/homebrew/bin:/usr/local/bin:/Applications/Docker.app/Contents/Resources/bin:/Users/<jenkins-user>/.docker/bin
```

`/opt/homebrew/bin` is the usual Apple Silicon Homebrew location and `/usr/local/bin` is the usual Intel Homebrew location; use the one returned by `brew --prefix`. The Docker Desktop CLI directory and the per-user `.docker/bin` directory must belong to the Jenkins service user, not necessarily the interactive macOS user. Confirm the effective configuration from a Jenkins shell step:

```sh
echo "$PATH"
command -v docker
docker version
```

The experimental local workspace was `/Users/juliobriones/ece-paris/devops-project`, with Jenkins configured to use that directory as the job's custom workspace. The pipeline itself remains portable because `DIR_PATH`, `SUM_PY_PATH`, and `TEST_FILE_PATH` are workspace-relative; use the equivalent absolute custom-workspace path when configuring another machine.

## Prerequisites on macOS

1. Install and start Docker Desktop.
2. Open Terminal in the project directory.
3. Confirm that Docker is available:

```sh
docker version
python3 --version
```

The Jenkins agent must also be a Unix-like agent with the Docker CLI and permission to access the Docker daemon. On macOS, a Jenkins agent running where Docker Desktop is available can use the same commands.

## Python validation

Run the script directly:

```sh
python3 sum.py 5 10
```

The normal output is a floating-point result ("15.0" for this example). Validate all six cases with a small tolerance:

```sh
set -eu
while read -r first second expected; do
    actual="$(python3 sum.py "$first" "$second")"
    python3 -c 'import math, sys; assert math.isclose(float(sys.argv[1]), float(sys.argv[2]), rel_tol=1e-9, abs_tol=1e-9)' "$actual" "$expected"
    printf 'PASS: %s + %s = %s\n' "$first" "$second" "$actual"
done < test_variables.txt
```

Check the invalid-argument exit code:

```sh
if python3 sum.py 5 >/dev/null 2>&1; then
    echo 'FAIL: one argument was accepted'
    exit 1
else
    echo 'PASS: wrong argument count returns exit code 1'
fi

if python3 sum.py not-a-number 10 >/dev/null 2>&1; then
    echo 'FAIL: non-numeric input was accepted'
    exit 1
else
    echo 'PASS: non-numeric input returns exit code 1'
fi
```

## Docker commands

Build the image from the current workspace:

```sh
docker build --tag ece-paris-devops-sum:local .
```

"docker build" creates an image from the "Dockerfile"; "--tag" gives it a local name and "." is the workspace-relative build context.

Run the script once by overriding the Dockerfile's long-running default command:

```sh
docker run --rm ece-paris-devops-sum:local python /app/sum.py 5 10
```

"docker run" creates a container; "--rm" removes it after the command exits; the remaining arguments run "sum.py" inside the image.

Run the default long-lived container for interactive inspection:

```sh
docker run --detach --name ece-paris-sum ece-paris-devops-sum:local
docker ps --filter name=ece-paris-sum
docker exec ece-paris-sum python /app/sum.py 3.5 7.2
```

"--detach" runs in the background, "docker ps" shows running containers, and "docker exec" runs a command in the already-running container. Stop and remove the named container when finished:

```sh
docker stop ece-paris-sum
docker rm ece-paris-sum
```

To validate all six cases inside a container, use this exact command sequence. The "trap" performs the same cleanup if a test fails:

```sh
set -eu
docker build --tag ece-paris-devops-sum:local .
container_id="$(docker run --detach ece-paris-devops-sum:local)"

cleanup() {
    docker stop "$container_id" >/dev/null 2>&1 || true
    docker rm "$container_id" >/dev/null 2>&1 || true
}
trap cleanup EXIT

while read -r first second expected; do
    actual="$(docker exec "$container_id" python /app/sum.py "$first" "$second")"
    python3 -c 'import math, sys; assert math.isclose(float(sys.argv[1]), float(sys.argv[2]), rel_tol=1e-9, abs_tol=1e-9)' "$actual" "$expected"
    printf 'PASS: %s + %s = %s\n' "$first" "$second" "$actual"
done < test_variables.txt
```

## Jenkins pipeline

The pipeline uses workspace-relative "DIR_PATH=." and "TEST_FILE_PATH=test_variables.txt". "SUM_PY_PATH=sum.py" is combined with the container's "/app" directory when "docker exec" runs the script.

### Stages

1. **Build** runs "docker build --tag \"$IMAGE_NAME\" \"$DIR_PATH\"".
2. **Run** starts the image with "docker run --detach" and stores the returned container ID in "CONTAINER_ID".
3. **Test** reads every non-empty line in "test_variables.txt", runs "/app/sum.py" through "docker exec", compares the result with a tolerance of "0.000001", prints an explicit "PASS" or "FAIL", and fails the build on a mismatch or command error.
4. **Deploy** is disabled by default. When "PUBLISH_IMAGE" is enabled, it logs in with the Jenkins "dockerhub-credentials" credential, tags the image as "DOCKER_HUB_USERNAME/DOCKER_HUB_REPOSITORY:latest", and pushes it with "docker push".
5. **Post cleanup** always runs "docker stop" and "docker rm" when a container ID exists, including after a failed stage.

Every pipeline shell step uses "sh", which is appropriate for a Unix Jenkins agent.

### Jenkins configuration

1. Create a Pipeline job and configure it to use this repository's "Jenkinsfile" (for example, **Pipeline script from SCM**).
2. Ensure the Jenkins agent has Docker CLI access and that Docker Desktop is running. Configure the PATH as described above.
3. Run the job with `PUBLISH_IMAGE=false` to execute Build, Run, and Test without contacting Docker Hub. The Docker Hub username may remain blank for this run.
4. For publishing, create a Docker Hub access token with permission to push to the target repository.
5. In **Manage Jenkins → Credentials → System → Global credentials**, add a **Username with password** credential with the exact ID `dockerhub-credentials`. Use the Docker Hub username as the username and the access token as the password. Do not put the token in source code or build parameters.
6. Run the job once so Jenkins exposes the parameters, then configure:
   - `DOCKER_HUB_USERNAME`: `juliobw` for the validated image;
   - `DOCKER_HUB_REPOSITORY`: `ece-paris-devops-sum`; and
   - `PUBLISH_IMAGE`: `true` only when the credential and repository are ready.

The default `PUBLISH_IMAGE=false` runs Build, Run, and Test without contacting Docker Hub. To run the complete CI/CD path, set `PUBLISH_IMAGE=true` with the credential ID and repository configured; Deploy then logs in with `docker login --password-stdin`, tags `juliobw/ece-paris-devops-sum:latest`, and pushes it. The Deploy stage must not be enabled without the Jenkins credential and a repository that the credential can push to.

### Groovy sandbox approvals

Confirmed for the validated environment: Builds #8 and #9 completed with the Jenkins pipeline sandbox enabled, and the `BigDecimal` construction and arithmetic used by the Test stage executed successfully. No sandbox approval blocked those two recorded runs.

The experimental record does not include the controller's individual approval-history entries, so the following are potentially required signatures on a fresh Jenkins controller rather than claims about approvals that were explicitly clicked:

```text
new java.math.BigDecimal java.lang.String
method java.math.BigDecimal subtract java.math.BigDecimal
method java.math.BigDecimal abs
method java.math.BigDecimal compareTo java.math.BigDecimal
```

If Jenkins reports one of these signatures under **Manage Jenkins → In-process Script Approval**, review the Jenkinsfile and approve only the required BigDecimal operation. Do not disable the Groovy sandbox. Signature names can vary slightly with Jenkins or plugin versions.

### Running with and without publishing

Without publishing:

1. Leave `PUBLISH_IMAGE` unchecked or set it to `false`.
2. Run the Pipeline job.
3. Confirm Build, Run, and Test succeed, six PASS messages appear, Deploy is skipped, and Post Actions clean up the container.

With publishing:

1. Configure `dockerhub-credentials` and create or confirm the target Docker Hub repository.
2. Set `DOCKER_HUB_USERNAME=juliobw`, `DOCKER_HUB_REPOSITORY=ece-paris-devops-sum`, and `PUBLISH_IMAGE=true`.
3. Run the Pipeline job and confirm the Deploy stage logs in, tags, and pushes `juliobw/ece-paris-devops-sum:latest`.
4. Verify the resulting repository at [Docker Hub: juliobw/ece-paris-devops-sum](https://hub.docker.com/r/juliobw/ece-paris-devops-sum).

The final preparation did not rerun Jenkins or publish another image.

The deployment commands are:

```sh
printf '%s' "$DOCKERHUB_TOKEN" | docker login --username "$DOCKERHUB_USERNAME" --password-stdin
docker tag "$IMAGE_NAME" "$DOCKER_HUB_IMAGE"
docker push "$DOCKER_HUB_IMAGE"
```

"docker login --password-stdin" keeps the token out of the command history and normal console arguments; "docker tag" adds the Docker Hub name to the local image; "docker push" uploads that tag.

## Verified experimental results

The following results are the recorded Jenkins and Docker results for this project; they are documented here without rerunning the pipeline:

| Run or stage | Result | Duration |
| --- | --- | ---: |
| Build #8 — CI without deployment | Successful | 10 seconds |
| Build #9 — CI/CD with deployment | Successful | 17 seconds |
| Build | Successful | 2 seconds |
| Run | Successful | 0.51 seconds |
| Test | Successful; all six numerical tests passed | 2 seconds |
| Deploy | Successful | 7 seconds |
| Post Actions | Successful cleanup | 4 seconds |

The `1.1 + 2.2` case produced `3.3000000000000003` and was accepted with the pipeline tolerance of `10^-6`. The published image was `juliobw/ece-paris-devops-sum:latest`; Docker Hub reported a repository size of 18.9 MB. A subsequent Docker pull and execution returned `15.0` for inputs `5` and `10`. The final container listing showed no residual containers matching the local project image.

## Screenshots for the submission

Capture screenshots that show:

1. Docker Desktop running and "docker version" succeeding.
2. The successful local "docker build" output.
3. "docker ps" showing the long-running container and "docker exec" printing a sum.
4. The Jenkins job configuration showing the Pipeline/Jenkinsfile and Unix agent.
5. The Jenkins credential entry showing the ID "dockerhub-credentials" without exposing the token.
6. The Jenkins stage view or console log with Build, Run, Test, and the six explicit "PASS" lines; include the green overall result.
7. The post-build container cleanup, such as "docker ps -a" showing that the test container is no longer present.
8. If publishing is intentionally enabled, the Docker Hub repository page showing the pushed "latest" tag and the corresponding successful Deploy stage.

Do not include passwords, access tokens, or other secrets in screenshots.
