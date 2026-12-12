
#python base image 

FROM python:3.12-slim

#Setting a work directory inside base image

WORKDIR /app

#Run the commands for installing required packages

RUN apt update && apt upgrade -y

COPY requirements.txt .

RUN pip install -r requirements.txt

#Copy the frontend files to image workdir

COPY . .

EXPOSE 8000


CMD ["sh", "entrypoint.sh"]

