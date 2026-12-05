from flask import Response, jsonify


def to_http(state: str) -> Response:
    status = 201
    if state == "DepositDeclined":
        status = 402
    elif state == "RoomWithdrawn":
        status = 409
    elif state == "DepositUnconfirmed":
        status = 503
    elif state == "BookingInProgress":
        status = 409
    elif state == "Unavailable":
        status = 409
    response = jsonify(type="about:blank", title=state, status=status, detail=state)
    response.status_code = status
    if state == "BookingInProgress":
        response.headers["Retry-After"] = "1"
    response.mimetype = "application/problem+json"
    return response
