FROM node:20-alpine

WORKDIR /app

COPY package*.json ./
RUN npm install

COPY . .

# Expose Vite dev server port
EXPOSE 3000

# Start Vite with host exposed
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "3000"]
