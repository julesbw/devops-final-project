pipeline {
    agent any

    parameters {
        string(
            name: 'DOCKER_HUB_USERNAME',
            defaultValue: '',
            description: 'Docker Hub username or namespace used for the image tag.'
        )
        string(
            name: 'DOCKER_HUB_REPOSITORY',
            defaultValue: 'ece-paris-devops-sum',
            description: 'Existing Docker Hub repository name.'
        )
        booleanParam(
            name: 'PUBLISH_IMAGE',
            defaultValue: false,
            description: 'Enable only after the dockerhub-credentials Jenkins credential is configured.'
        )
    }

    environment {
        SUM_PY_PATH = 'sum.py'
        DIR_PATH = '.'
        TEST_FILE_PATH = 'test_variables.txt'
        IMAGE_NAME = 'ece-paris-devops-sum'
    }

    stages {
        stage('Build') {
            steps {
                sh '''
                    set -eu
                    docker build --tag "$IMAGE_NAME" "$DIR_PATH"
                '''
            }
        }

        stage('Run') {
            steps {
                script {
                    env.CONTAINER_ID = sh(
                        script: 'docker run --detach "$IMAGE_NAME"',
                        returnStdout: true
                    ).trim()

                    if (!env.CONTAINER_ID) {
                        error('FAIL: docker run did not return a container ID.')
                    }

                    echo "Container started: ${env.CONTAINER_ID}"
                }
            }
        }

        stage('Test') {
            steps {
                script {
                    def testLines = readFile(file: env.TEST_FILE_PATH)
                        .readLines()
                        .collect { it.trim() }
                        .findAll { it }
                    def tolerance = new BigDecimal('0.000001')

                    if (testLines.isEmpty()) {
                        echo 'FAIL: test_variables.txt is empty.'
                        error('No tests were available.')
                    }

                    testLines.eachWithIndex { line, index ->
                        def values = line.split(/\s+/)
                        def testNumber = index + 1

                        if (values.size() != 3) {
                            echo "FAIL: test ${testNumber} is malformed: ${line}"
                            error("Malformed test ${testNumber}.")
                        }

                        def arg1 = values[0]
                        def arg2 = values[1]
                        def expectedSum

                        try {
                            expectedSum = new BigDecimal(values[2])
                        } catch (Exception exception) {
                            echo "FAIL: test ${testNumber} has an invalid expected sum: ${values[2]}"
                            throw exception
                        }

                        def output
                        try {
                            output = sh(
                                script: 'docker exec "$CONTAINER_ID" python "/app/$SUM_PY_PATH" "' + arg1 + '" "' + arg2 + '"',
                                returnStdout: true
                            ).trim()
                        } catch (Exception exception) {
                            echo "FAIL: test ${testNumber} could not execute sum.py."
                            throw exception
                        }

                        BigDecimal actualSum
                        try {
                            def outputLines = output.readLines().findAll { it.trim() }
                            if (outputLines.isEmpty()) {
                                throw new IllegalArgumentException('sum.py produced no output.')
                            }
                            actualSum = new BigDecimal(outputLines.last().trim())
                        } catch (Exception exception) {
                            echo "FAIL: test ${testNumber} produced non-numeric output: ${output}"
                            throw exception
                        }

                        def difference = actualSum.subtract(expectedSum).abs()
                        if (difference.compareTo(tolerance) <= 0) {
                            echo "PASS: test ${testNumber}: ${arg1} + ${arg2} = ${actualSum}"
                        } else {
                            echo "FAIL: test ${testNumber}: expected ${expectedSum}, got ${actualSum}"
                            error("Numerical mismatch in test ${testNumber}.")
                        }
                    }
                }
            }
        }

        stage('Deploy') {
            when {
                expression { params.PUBLISH_IMAGE }
            }
            steps {
                script {
                    def username = params.DOCKER_HUB_USERNAME?.trim()
                    def repository = params.DOCKER_HUB_REPOSITORY?.trim()

                    if (!username || !repository) {
                        echo 'FAIL: Docker Hub username and repository are required for deployment.'
                        error('Missing Docker Hub image configuration.')
                    }

                    env.DOCKER_HUB_IMAGE = "${username}/${repository}:latest"

                    withCredentials([
                        usernamePassword(
                            credentialsId: 'dockerhub-credentials',
                            usernameVariable: 'DOCKERHUB_USERNAME',
                            passwordVariable: 'DOCKERHUB_TOKEN'
                        )
                    ]) {
                        sh '''
                            set -eu
                            printf '%s' "$DOCKERHUB_TOKEN" | docker login --username "$DOCKERHUB_USERNAME" --password-stdin
                            docker tag "$IMAGE_NAME" "$DOCKER_HUB_IMAGE"
                            docker push "$DOCKER_HUB_IMAGE"
                        '''
                    }

                    echo "Published ${env.DOCKER_HUB_IMAGE}"
                }
            }
        }
    }

    post {
        always {
            sh '''
                if [ -n "${CONTAINER_ID:-}" ]; then
                    docker stop "$CONTAINER_ID" >/dev/null 2>&1 || true
                    docker rm "$CONTAINER_ID" >/dev/null 2>&1 || true
                fi
            '''
        }
    }
}
