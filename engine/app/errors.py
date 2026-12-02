"""Sve greške API vraća u istom obliku:

{"error": {"code": "...", "message": "...", "details": {...}}}
"""
from flask import Flask, jsonify
from marshmallow import ValidationError
from werkzeug.exceptions import HTTPException

from .extensions import jwt


class ApiError(Exception):
    """Greška koju bacaju rute i servisi, npr. ApiError(403, "forbidden", "Nemate pravo.")."""

    def __init__(self, status: int, code: str, message: str, details=None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details


def error_response(status: int, code: str, message: str, details=None):
    error = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return jsonify(error=error), status


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(ApiError)
    def handle_api_error(err):
        return error_response(err.status, err.code, err.message, err.details)

    @app.errorhandler(ValidationError)
    def handle_validation_error(err):
        return error_response(422, "validation_error", "Podaci nisu ispravni.", err.messages)

    @app.errorhandler(HTTPException)
    def handle_http_error(err):
        code = err.name.lower().replace(" ", "_")
        return error_response(err.code, code, err.description)

    @app.errorhandler(Exception)
    def handle_unexpected_error(err):
        app.logger.exception("Neočekivana greška")
        return error_response(500, "internal_error", "Došlo je do greške na serveru.")


@jwt.unauthorized_loader
def _missing_token(reason):
    return error_response(401, "token_missing", "Potrebna je prijava.")


@jwt.invalid_token_loader
def _invalid_token(reason):
    return error_response(401, "token_invalid", "Token nije ispravan.")


@jwt.expired_token_loader
def _expired_token(header, payload):
    return error_response(401, "token_expired", "Prijava je istekla.")


@jwt.revoked_token_loader
def _revoked_token(header, payload):
    return error_response(401, "token_revoked", "Odjavljeni ste. Prijavite se ponovo.")
