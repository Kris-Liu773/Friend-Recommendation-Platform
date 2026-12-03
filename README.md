# Friend-Recommendation-Platform
The overall goal is to establish a friend-recommendation platform. The platform helps find friends and organize interest-based activities. 

If building the server independently:

Build the zip:
python tools/build_lambdas.py
Upload build/friendapp.zip to the friendapp Lambda.
Point every API Gateway route at friendapp, with Lambda proxy integration on.
Choose Deploy API, stage test.
Check with:
curl.exe https://fvd3iffzh8.execute-api.us-east-2.amazonaws.com/test/ping

It should return data: {"status": "ok"}, informing the client that the web-server is up and running.


To run the client:
In the CS310-client-image folder that was provided in class, run ./docker/run to create the docker container. Navigate to the project located in the folder "Friend-Recommendation-Platform-main". Once in the location of this project, type and enter "python3 client.py" to start the project client. Follow the terminal instructions to use the web-server.
