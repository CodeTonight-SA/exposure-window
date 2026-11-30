FROM python:3.12.8-slim AS build
RUN python -c "print('fixture')"

FROM build
CMD ["python", "-c", "print('fixture')"]
