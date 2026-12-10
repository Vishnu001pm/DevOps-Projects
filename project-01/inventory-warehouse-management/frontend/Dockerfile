
#Base image for frontend

FROM nginx:alpine 

#Copy all frontend files to images nginx's web root

COPY . /usr/share/nginx/html/

#Expose the nginx default port (http)

EXPOSE 80

#Start the nginx when starting the container

CMD ["nginx", "-g", "daemon off;"]

