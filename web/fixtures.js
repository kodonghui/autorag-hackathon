// Generated from docs/06-api/openapi.json named examples.
export default {
  "api01": {
    "200": {
      "normal": {
        "ok": true,
        "qwen": "ok",
        "autorag": "ok"
      }
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api02": {
    "200": {
      "normal": {
        "id": "case-1",
        "title": "PJ-018",
        "status": "approved",
        "collectionClosed": true,
        "latestVersion": 1,
        "searchableVersion": 1,
        "members": {
          "A": "전임자",
          "B": "후임자",
          "C": "상급자"
        }
      },
      "pre_approval": {
        "id": "case-1",
        "title": "PJ-018",
        "status": "collecting",
        "collectionClosed": false,
        "latestVersion": null,
        "searchableVersion": null,
        "members": {
          "A": "전임자",
          "B": "후임자",
          "C": "상급자"
        }
      },
      "first_index_building": {
        "id": "case-1",
        "title": "PJ-018",
        "status": "approved",
        "collectionClosed": true,
        "latestVersion": 1,
        "searchableVersion": null,
        "members": {
          "A": "전임자",
          "B": "후임자",
          "C": "상급자"
        }
      },
      "stale_index": {
        "id": "case-1",
        "title": "PJ-018",
        "status": "approved",
        "collectionClosed": true,
        "latestVersion": 2,
        "searchableVersion": 1,
        "members": {
          "A": "전임자",
          "B": "후임자",
          "C": "상급자"
        }
      }
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api03": {
    "200": {
      "normal": {
        "accepted": [
          {
            "id": "file-1",
            "name": "발주서.docx",
            "type": "docx",
            "stage": "extracted",
            "status": "done"
          }
        ],
        "rejected": [
          {
            "name": "image.jpg",
            "reason": "unsupported_type"
          }
        ]
      }
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "409": {
      "normal": {
        "error": {
          "code": "INVALID_STATE",
          "message": "요청을 처리할 수 없습니다"
        }
      },
      "collection_closed": {
        "error": {
          "code": "COLLECTION_CLOSED",
          "message": "현재 상태에서 실행할 수 없습니다"
        }
      },
      "locked": {
        "error": {
          "code": "LOCKED",
          "message": "현재 상태에서 실행할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api04": {
    "200": {
      "normal": [
        {
          "id": "file-1",
          "name": "발주서.docx",
          "type": "docx",
          "stage": "extracted",
          "status": "done"
        }
      ],
      "processing": [
        {
          "id": "file-1",
          "name": "발주서.docx",
          "type": "docx",
          "stage": "masked",
          "status": "processing"
        }
      ],
      "failed": [
        {
          "id": "file-1",
          "name": "발주서.docx",
          "type": "docx",
          "stage": "masked",
          "status": "failed",
          "error": "자료 색인 실패"
        }
      ]
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api05": {
    "200": {
      "normal": {
        "status": "processing",
        "files": [
          {
            "id": "file-1",
            "name": "발주서.docx",
            "type": "docx",
            "stage": "uploaded",
            "status": "queued"
          }
        ]
      }
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "409": {
      "normal": {
        "error": {
          "code": "INVALID_STATE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "503": {
      "normal": {
        "error": {
          "code": "AI_UNAVAILABLE",
          "message": "필수 AI 설정이 없어 작업을 시작할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api07": {
    "200": {
      "normal": {
        "status": "draft",
        "reviewId": null,
        "items": [
          {
            "key": "po_number",
            "label": "발주 번호",
            "value": "PJ-018-PO",
            "source": {
              "kind": "file",
              "file": "발주서.docx",
              "locator": "1쪽"
            },
            "state": "filled"
          }
        ],
        "markdown": "# PJ-018",
        "questions": [
          {
            "id": "question-1",
            "itemKey": "extra_next_inspection",
            "text": "다음 정기 점검 날짜와 담당은?",
            "state": "open"
          },
          {
            "id": "question-2",
            "itemKey": "extra_maintenance_contract",
            "text": "유지보수 계약 체결 여부",
            "state": "open"
          }
        ],
        "basedOnVersion": null,
        "canSubmit": false,
        "missingItems": [
          "open_issues"
        ],
        "botStatus": "ok"
      },
      "unfilled": {
        "status": "draft",
        "reviewId": null,
        "items": [
          {
            "key": "po_number",
            "label": "발주 번호",
            "value": "PJ-018-PO",
            "source": {
              "kind": "file",
              "file": "발주서.docx",
              "locator": "1쪽"
            },
            "state": "filled"
          },
          {
            "key": "open_issues",
            "label": "진행 중 이슈·다음 할 일",
            "value": null,
            "source": null,
            "state": "empty",
            "fileValue": null,
            "candidates": [
              {
                "key": "open_issues",
                "label": "진행 중 이슈·다음 할 일",
                "value": null,
                "date": null,
                "source": {
                  "kind": "file",
                  "file": "회의록.docx",
                  "locator": "1쪽"
                },
                "previousValue": null,
                "reason": null,
                "id": "k2",
                "isLatest": false,
                "confirmedByA": false
              }
            ]
          }
        ],
        "markdown": "# PJ-018",
        "questions": [
          {
            "id": "question-1",
            "itemKey": "extra_next_inspection",
            "text": "다음 정기 점검 날짜와 담당은?",
            "state": "open"
          },
          {
            "id": "question-2",
            "itemKey": "extra_maintenance_contract",
            "text": "유지보수 계약 체결 여부",
            "state": "open"
          }
        ],
        "basedOnVersion": null,
        "canSubmit": false,
        "missingItems": [
          "open_issues"
        ],
        "botStatus": "ok"
      },
      "running": {
        "status": "draft",
        "reviewId": null,
        "items": [
          {
            "key": "po_number",
            "label": "발주 번호",
            "value": "PJ-018-PO",
            "source": {
              "kind": "file",
              "file": "발주서.docx",
              "locator": "1쪽"
            },
            "state": "filled"
          }
        ],
        "markdown": "# PJ-018",
        "questions": [
          {
            "id": "question-1",
            "itemKey": "extra_next_inspection",
            "text": "다음 정기 점검 날짜와 담당은?",
            "state": "open"
          },
          {
            "id": "question-2",
            "itemKey": "extra_maintenance_contract",
            "text": "유지보수 계약 체결 여부",
            "state": "open"
          }
        ],
        "basedOnVersion": null,
        "canSubmit": false,
        "missingItems": [
          "open_issues"
        ],
        "botStatus": "running"
      }
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "409": {
      "normal": {
        "error": {
          "code": "INVALID_STATE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "503": {
      "normal": {
        "error": {
          "code": "AI_UNAVAILABLE",
          "message": "필수 AI 설정이 없어 작업을 시작할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api08": {
    "200": {
      "normal": {
        "status": "draft",
        "reviewId": null,
        "items": [
          {
            "key": "po_number",
            "label": "발주 번호",
            "value": "PJ-018-PO",
            "source": {
              "kind": "file",
              "file": "발주서.docx",
              "locator": "1쪽"
            },
            "state": "filled"
          }
        ],
        "markdown": "# PJ-018",
        "questions": [
          {
            "id": "question-1",
            "itemKey": "extra_next_inspection",
            "text": "다음 정기 점검 날짜와 담당은?",
            "state": "open"
          },
          {
            "id": "question-2",
            "itemKey": "extra_maintenance_contract",
            "text": "유지보수 계약 체결 여부",
            "state": "open"
          }
        ],
        "basedOnVersion": null,
        "canSubmit": false,
        "missingItems": [
          "open_issues"
        ],
        "botStatus": "ok"
      },
      "unfilled": {
        "status": "draft",
        "reviewId": null,
        "items": [
          {
            "key": "po_number",
            "label": "발주 번호",
            "value": "PJ-018-PO",
            "source": {
              "kind": "file",
              "file": "발주서.docx",
              "locator": "1쪽"
            },
            "state": "filled"
          },
          {
            "key": "open_issues",
            "label": "진행 중 이슈·다음 할 일",
            "value": null,
            "source": null,
            "state": "empty",
            "fileValue": null,
            "candidates": [
              {
                "key": "open_issues",
                "label": "진행 중 이슈·다음 할 일",
                "value": null,
                "date": null,
                "source": {
                  "kind": "file",
                  "file": "회의록.docx",
                  "locator": "1쪽"
                },
                "previousValue": null,
                "reason": null,
                "id": "k2",
                "isLatest": false,
                "confirmedByA": false
              }
            ]
          }
        ],
        "markdown": "# PJ-018",
        "questions": [
          {
            "id": "question-1",
            "itemKey": "extra_next_inspection",
            "text": "다음 정기 점검 날짜와 담당은?",
            "state": "open"
          },
          {
            "id": "question-2",
            "itemKey": "extra_maintenance_contract",
            "text": "유지보수 계약 체결 여부",
            "state": "open"
          }
        ],
        "basedOnVersion": null,
        "canSubmit": false,
        "missingItems": [
          "open_issues"
        ],
        "botStatus": "ok"
      },
      "bot_failed": {
        "status": "draft",
        "reviewId": null,
        "items": [
          {
            "key": "po_number",
            "label": "발주 번호",
            "value": "PJ-018-PO",
            "source": {
              "kind": "file",
              "file": "발주서.docx",
              "locator": "1쪽"
            },
            "state": "filled"
          }
        ],
        "markdown": "# PJ-018",
        "questions": [
          {
            "id": "question-1",
            "itemKey": "extra_next_inspection",
            "text": "다음 정기 점검 날짜와 담당은?",
            "state": "open"
          },
          {
            "id": "question-2",
            "itemKey": "extra_maintenance_contract",
            "text": "유지보수 계약 체결 여부",
            "state": "open"
          }
        ],
        "basedOnVersion": null,
        "canSubmit": false,
        "missingItems": [
          "open_issues"
        ],
        "botStatus": "failed",
        "botReason": "error"
      },
      "running": {
        "status": "draft",
        "reviewId": null,
        "items": [
          {
            "key": "po_number",
            "label": "발주 번호",
            "value": "PJ-018-PO",
            "source": {
              "kind": "file",
              "file": "발주서.docx",
              "locator": "1쪽"
            },
            "state": "filled"
          }
        ],
        "markdown": "# PJ-018",
        "questions": [
          {
            "id": "question-1",
            "itemKey": "extra_next_inspection",
            "text": "다음 정기 점검 날짜와 담당은?",
            "state": "open"
          },
          {
            "id": "question-2",
            "itemKey": "extra_maintenance_contract",
            "text": "유지보수 계약 체결 여부",
            "state": "open"
          }
        ],
        "basedOnVersion": null,
        "canSubmit": false,
        "missingItems": [
          "open_issues"
        ],
        "botStatus": "running"
      }
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api09": {
    "200": {
      "normal": {
        "status": "draft",
        "reviewId": null,
        "items": [
          {
            "key": "po_number",
            "label": "발주 번호",
            "value": "PJ-018-PO",
            "source": {
              "kind": "file",
              "file": "발주서.docx",
              "locator": "1쪽"
            },
            "state": "filled"
          }
        ],
        "markdown": "# PJ-018",
        "questions": [
          {
            "id": "question-1",
            "itemKey": "extra_next_inspection",
            "text": "다음 정기 점검 날짜와 담당은?",
            "state": "open"
          },
          {
            "id": "question-2",
            "itemKey": "extra_maintenance_contract",
            "text": "유지보수 계약 체결 여부",
            "state": "open"
          }
        ],
        "basedOnVersion": null,
        "canSubmit": false,
        "missingItems": [
          "open_issues"
        ],
        "botStatus": "ok"
      },
      "unfilled": {
        "status": "draft",
        "reviewId": null,
        "items": [
          {
            "key": "po_number",
            "label": "발주 번호",
            "value": "PJ-018-PO",
            "source": {
              "kind": "file",
              "file": "발주서.docx",
              "locator": "1쪽"
            },
            "state": "filled"
          },
          {
            "key": "open_issues",
            "label": "진행 중 이슈·다음 할 일",
            "value": null,
            "source": null,
            "state": "empty",
            "fileValue": null,
            "candidates": [
              {
                "key": "open_issues",
                "label": "진행 중 이슈·다음 할 일",
                "value": null,
                "date": null,
                "source": {
                  "kind": "file",
                  "file": "회의록.docx",
                  "locator": "1쪽"
                },
                "previousValue": null,
                "reason": null,
                "id": "k2",
                "isLatest": false,
                "confirmedByA": false
              }
            ]
          }
        ],
        "markdown": "# PJ-018",
        "questions": [
          {
            "id": "question-1",
            "itemKey": "extra_next_inspection",
            "text": "다음 정기 점검 날짜와 담당은?",
            "state": "open"
          },
          {
            "id": "question-2",
            "itemKey": "extra_maintenance_contract",
            "text": "유지보수 계약 체결 여부",
            "state": "open"
          }
        ],
        "basedOnVersion": null,
        "canSubmit": false,
        "missingItems": [
          "open_issues"
        ],
        "botStatus": "ok"
      }
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "409": {
      "normal": {
        "error": {
          "code": "INVALID_STATE",
          "message": "요청을 처리할 수 없습니다"
        }
      },
      "locked": {
        "error": {
          "code": "LOCKED",
          "message": "현재 상태에서 실행할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api10": {
    "200": {
      "normal": {
        "status": "draft",
        "reviewId": null,
        "items": [
          {
            "key": "po_number",
            "label": "발주 번호",
            "value": "PJ-018-PO",
            "source": {
              "kind": "file",
              "file": "발주서.docx",
              "locator": "1쪽"
            },
            "state": "filled"
          }
        ],
        "markdown": "# PJ-018",
        "questions": [
          {
            "id": "question-1",
            "itemKey": "extra_next_inspection",
            "text": "다음 정기 점검 날짜와 담당은?",
            "state": "open"
          },
          {
            "id": "question-2",
            "itemKey": "extra_maintenance_contract",
            "text": "유지보수 계약 체결 여부",
            "state": "open"
          }
        ],
        "basedOnVersion": null,
        "canSubmit": false,
        "missingItems": [
          "open_issues"
        ],
        "botStatus": "ok"
      },
      "unfilled": {
        "status": "draft",
        "reviewId": null,
        "items": [
          {
            "key": "po_number",
            "label": "발주 번호",
            "value": "PJ-018-PO",
            "source": {
              "kind": "file",
              "file": "발주서.docx",
              "locator": "1쪽"
            },
            "state": "filled"
          },
          {
            "key": "open_issues",
            "label": "진행 중 이슈·다음 할 일",
            "value": null,
            "source": null,
            "state": "empty",
            "fileValue": null,
            "candidates": [
              {
                "key": "open_issues",
                "label": "진행 중 이슈·다음 할 일",
                "value": null,
                "date": null,
                "source": {
                  "kind": "file",
                  "file": "회의록.docx",
                  "locator": "1쪽"
                },
                "previousValue": null,
                "reason": null,
                "id": "k2",
                "isLatest": false,
                "confirmedByA": false
              }
            ]
          }
        ],
        "markdown": "# PJ-018",
        "questions": [
          {
            "id": "question-1",
            "itemKey": "extra_next_inspection",
            "text": "다음 정기 점검 날짜와 담당은?",
            "state": "open"
          },
          {
            "id": "question-2",
            "itemKey": "extra_maintenance_contract",
            "text": "유지보수 계약 체결 여부",
            "state": "open"
          }
        ],
        "basedOnVersion": null,
        "canSubmit": false,
        "missingItems": [
          "open_issues"
        ],
        "botStatus": "ok"
      }
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "409": {
      "normal": {
        "error": {
          "code": "INVALID_STATE",
          "message": "요청을 처리할 수 없습니다"
        }
      },
      "locked": {
        "error": {
          "code": "LOCKED",
          "message": "현재 상태에서 실행할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api11": {
    "200": {
      "normal": {
        "status": "pending",
        "reviewId": "review-1",
        "items": [
          {
            "key": "po_number",
            "label": "발주 번호",
            "value": "PJ-018-PO",
            "source": {
              "kind": "file",
              "file": "발주서.docx",
              "locator": "1쪽"
            },
            "state": "filled"
          },
          {
            "key": "extra_next_inspection",
            "label": "다음 정기 점검 날짜·담당",
            "value": "2027-01-15 정기 점검, 담당 C",
            "source": {
              "kind": "A"
            },
            "state": "filled"
          },
          {
            "key": "extra_maintenance_contract",
            "label": "유지보수 계약 체결 여부",
            "value": "모름",
            "source": {
              "kind": "A"
            },
            "state": "unknown"
          }
        ],
        "markdown": "# PJ-018",
        "questions": [
          {
            "id": "question-1",
            "itemKey": "extra_next_inspection",
            "text": "다음 정기 점검 날짜와 담당은?",
            "state": "answered"
          },
          {
            "id": "question-2",
            "itemKey": "extra_maintenance_contract",
            "text": "유지보수 계약 체결 여부",
            "state": "unknown"
          }
        ],
        "basedOnVersion": null,
        "canSubmit": false,
        "missingItems": [],
        "botStatus": "ok"
      }
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "409": {
      "normal": {
        "error": {
          "code": "INVALID_STATE",
          "message": "요청을 처리할 수 없습니다"
        }
      },
      "locked": {
        "error": {
          "code": "LOCKED",
          "message": "현재 상태에서 실행할 수 없습니다"
        }
      }
    },
    "422": {
      "normal": {
        "error": {
          "code": "MISSING_ITEMS",
          "message": "요청을 처리할 수 없습니다"
        },
        "items": [
          "open_issues"
        ]
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api12": {
    "200": {
      "normal": {
        "version": 1,
        "approvedAt": "2026-12-10T15:00:00+09:00",
        "cause": "approval",
        "markdown": "# PJ-018",
        "items": [
          {
            "key": "po_number",
            "label": "발주 번호",
            "value": "PJ-018-PO",
            "source": {
              "kind": "file",
              "file": "발주서.docx",
              "locator": "1쪽"
            },
            "state": "filled"
          },
          {
            "key": "extra_next_inspection",
            "label": "다음 정기 점검 날짜·담당",
            "value": "2027-01-15 정기 점검, 담당 C",
            "source": {
              "kind": "A"
            },
            "state": "filled"
          },
          {
            "key": "extra_maintenance_contract",
            "label": "유지보수 계약 체결 여부",
            "value": "모름",
            "source": {
              "kind": "A"
            },
            "state": "unknown"
          }
        ],
        "indexStatus": "building",
        "packageStatus": "building",
        "packageUrl": null
      },
      "replayed": {
        "version": 1,
        "approvedAt": "2026-12-10T15:00:00+09:00",
        "cause": "approval",
        "markdown": "# PJ-018",
        "items": [
          {
            "key": "po_number",
            "label": "발주 번호",
            "value": "PJ-018-PO",
            "source": {
              "kind": "file",
              "file": "발주서.docx",
              "locator": "1쪽"
            },
            "state": "filled"
          },
          {
            "key": "extra_next_inspection",
            "label": "다음 정기 점검 날짜·담당",
            "value": "2027-01-15 정기 점검, 담당 C",
            "source": {
              "kind": "A"
            },
            "state": "filled"
          },
          {
            "key": "extra_maintenance_contract",
            "label": "유지보수 계약 체결 여부",
            "value": "모름",
            "source": {
              "kind": "A"
            },
            "state": "unknown"
          }
        ],
        "indexStatus": "ready",
        "packageStatus": "ready",
        "packageUrl": "/api/cases/case-1/package?version=1"
      }
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "409": {
      "normal": {
        "error": {
          "code": "INVALID_STATE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api13": {
    "200": {
      "normal": {
        "status": "draft",
        "reviewId": null,
        "items": [
          {
            "key": "po_number",
            "label": "발주 번호",
            "value": "PJ-018-PO",
            "source": {
              "kind": "file",
              "file": "발주서.docx",
              "locator": "1쪽"
            },
            "state": "filled"
          }
        ],
        "markdown": "# PJ-018",
        "questions": [
          {
            "id": "question-1",
            "itemKey": "extra_next_inspection",
            "text": "다음 정기 점검 날짜와 담당은?",
            "state": "open"
          },
          {
            "id": "question-2",
            "itemKey": "extra_maintenance_contract",
            "text": "유지보수 계약 체결 여부",
            "state": "open"
          }
        ],
        "basedOnVersion": null,
        "canSubmit": false,
        "missingItems": [
          "open_issues"
        ],
        "rejectReason": "추가 확인 필요",
        "botStatus": "ok"
      },
      "unfilled": {
        "status": "draft",
        "reviewId": null,
        "items": [
          {
            "key": "po_number",
            "label": "발주 번호",
            "value": "PJ-018-PO",
            "source": {
              "kind": "file",
              "file": "발주서.docx",
              "locator": "1쪽"
            },
            "state": "filled"
          },
          {
            "key": "open_issues",
            "label": "진행 중 이슈·다음 할 일",
            "value": null,
            "source": null,
            "state": "empty",
            "fileValue": null,
            "candidates": [
              {
                "key": "open_issues",
                "label": "진행 중 이슈·다음 할 일",
                "value": null,
                "date": null,
                "source": {
                  "kind": "file",
                  "file": "회의록.docx",
                  "locator": "1쪽"
                },
                "previousValue": null,
                "reason": null,
                "id": "k2",
                "isLatest": false,
                "confirmedByA": false
              }
            ]
          }
        ],
        "markdown": "# PJ-018",
        "questions": [
          {
            "id": "question-1",
            "itemKey": "extra_next_inspection",
            "text": "다음 정기 점검 날짜와 담당은?",
            "state": "open"
          },
          {
            "id": "question-2",
            "itemKey": "extra_maintenance_contract",
            "text": "유지보수 계약 체결 여부",
            "state": "open"
          }
        ],
        "basedOnVersion": null,
        "canSubmit": false,
        "missingItems": [
          "open_issues"
        ],
        "rejectReason": "추가 확인 필요",
        "botStatus": "ok"
      }
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "409": {
      "normal": {
        "error": {
          "code": "INVALID_STATE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api14": {
    "200": {
      "normal": {
        "version": 1,
        "approvedAt": "2026-12-10T15:00:00+09:00",
        "cause": "approval",
        "markdown": "# PJ-018",
        "items": [
          {
            "key": "po_number",
            "label": "발주 번호",
            "value": "PJ-018-PO",
            "source": {
              "kind": "file",
              "file": "발주서.docx",
              "locator": "1쪽"
            },
            "state": "filled"
          },
          {
            "key": "extra_next_inspection",
            "label": "다음 정기 점검 날짜·담당",
            "value": "2027-01-15 정기 점검, 담당 C",
            "source": {
              "kind": "A"
            },
            "state": "filled"
          },
          {
            "key": "extra_maintenance_contract",
            "label": "유지보수 계약 체결 여부",
            "value": "모름",
            "source": {
              "kind": "A"
            },
            "state": "unknown"
          }
        ],
        "indexStatus": "ready",
        "packageStatus": "ready",
        "packageUrl": "/api/cases/case-1/package?version=1"
      },
      "package_building": {
        "version": 1,
        "approvedAt": "2026-12-10T15:00:00+09:00",
        "cause": "approval",
        "markdown": "# PJ-018",
        "items": [
          {
            "key": "po_number",
            "label": "발주 번호",
            "value": "PJ-018-PO",
            "source": {
              "kind": "file",
              "file": "발주서.docx",
              "locator": "1쪽"
            },
            "state": "filled"
          },
          {
            "key": "extra_next_inspection",
            "label": "다음 정기 점검 날짜·담당",
            "value": "2027-01-15 정기 점검, 담당 C",
            "source": {
              "kind": "A"
            },
            "state": "filled"
          },
          {
            "key": "extra_maintenance_contract",
            "label": "유지보수 계약 체결 여부",
            "value": "모름",
            "source": {
              "kind": "A"
            },
            "state": "unknown"
          }
        ],
        "indexStatus": "ready",
        "packageStatus": "building",
        "packageUrl": null
      }
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      },
      "not_approved": {
        "error": {
          "code": "NOT_APPROVED",
          "message": "아직 승인된 인수인계서 없음"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api15": {
    "200": {
      "normal": [
        {
          "version": 1,
          "approvedAt": "2026-12-10T15:00:00+09:00",
          "cause": "approval",
          "markdown": "# PJ-018",
          "items": [
            {
              "key": "po_number",
              "label": "발주 번호",
              "value": "PJ-018-PO",
              "source": {
                "kind": "file",
                "file": "발주서.docx",
                "locator": "1쪽"
              },
              "state": "filled"
            },
            {
              "key": "extra_next_inspection",
              "label": "다음 정기 점검 날짜·담당",
              "value": "2027-01-15 정기 점검, 담당 C",
              "source": {
                "kind": "A"
              },
              "state": "filled"
            },
            {
              "key": "extra_maintenance_contract",
              "label": "유지보수 계약 체결 여부",
              "value": "모름",
              "source": {
                "kind": "A"
              },
              "state": "unknown"
            }
          ],
          "indexStatus": "ready",
          "packageStatus": "ready",
          "packageUrl": "/api/cases/case-1/package?version=1"
        }
      ],
      "package_building": [
        {
          "version": 1,
          "approvedAt": "2026-12-10T15:00:00+09:00",
          "cause": "approval",
          "markdown": "# PJ-018",
          "items": [
            {
              "key": "po_number",
              "label": "발주 번호",
              "value": "PJ-018-PO",
              "source": {
                "kind": "file",
                "file": "발주서.docx",
                "locator": "1쪽"
              },
              "state": "filled"
            },
            {
              "key": "extra_next_inspection",
              "label": "다음 정기 점검 날짜·담당",
              "value": "2027-01-15 정기 점검, 담당 C",
              "source": {
                "kind": "A"
              },
              "state": "filled"
            },
            {
              "key": "extra_maintenance_contract",
              "label": "유지보수 계약 체결 여부",
              "value": "모름",
              "source": {
                "kind": "A"
              },
              "state": "unknown"
            }
          ],
          "indexStatus": "ready",
          "packageStatus": "building",
          "packageUrl": null
        }
      ],
      "failed": [
        {
          "version": 1,
          "approvedAt": "2026-12-10T15:00:00+09:00",
          "cause": "approval",
          "markdown": "# PJ-018",
          "items": [
            {
              "key": "po_number",
              "label": "발주 번호",
              "value": "PJ-018-PO",
              "source": {
                "kind": "file",
                "file": "발주서.docx",
                "locator": "1쪽"
              },
              "state": "filled"
            },
            {
              "key": "extra_next_inspection",
              "label": "다음 정기 점검 날짜·담당",
              "value": "2027-01-15 정기 점검, 담당 C",
              "source": {
                "kind": "A"
              },
              "state": "filled"
            },
            {
              "key": "extra_maintenance_contract",
              "label": "유지보수 계약 체결 여부",
              "value": "모름",
              "source": {
                "kind": "A"
              },
              "state": "unknown"
            }
          ],
          "indexStatus": "failed",
          "packageStatus": "failed",
          "packageUrl": null,
          "indexError": "색인 생성 실패",
          "packageError": "패키지 생성 실패"
        }
      ]
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      },
      "not_approved": {
        "error": {
          "code": "NOT_APPROVED",
          "message": "아직 승인된 인수인계서 없음"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api16": {
    "200": {
      "normal": {
        "id": "answer-1",
        "status": "ok",
        "text": "PJ-018-PO",
        "evidence": [
          {
            "id": "e1",
            "sourceKind": "file",
            "file": "발주서.docx",
            "locator": "1쪽",
            "snippet": "PJ-018-PO",
            "date": "2026-04-05"
          }
        ],
        "version": 1,
        "latestVersion": 1,
        "trace": {
          "autorag": {
            "called": true,
            "ok": true,
            "query": "발주 번호",
            "ms": 20000,
            "hits": 1,
            "toolCalls": 1,
            "evidenceIds": [
              "e1"
            ]
          },
          "qwen": {
            "called": true,
            "model": "qwen3.7-plus",
            "ms": 1000
          },
          "requestTraceId": "request-answer-normal",
          "langsmithRunId": "00000000-0000-4000-8000-000000000001"
        }
      },
      "unknown": {
        "id": "answer-2",
        "status": "unknown",
        "text": "모름",
        "evidence": [],
        "version": 1,
        "latestVersion": 1,
        "trace": {
          "autorag": {
            "called": true,
            "ok": true,
            "query": "유지보수 계약 체결 여부",
            "ms": 20000,
            "hits": 0,
            "toolCalls": 1,
            "evidenceIds": []
          },
          "qwen": {
            "called": true,
            "model": "qwen3.7-plus",
            "ms": 1000
          },
          "requestTraceId": "request-answer-unknown"
        }
      },
      "out_of_scope": {
        "id": "answer-1",
        "status": "out_of_scope",
        "text": "이 인수인계 업무에 대한 질문만 답할 수 있어요",
        "evidence": [],
        "version": 1,
        "latestVersion": 1,
        "trace": {
          "autorag": {
            "called": false,
            "ok": false,
            "query": "",
            "ms": 0,
            "hits": 0,
            "toolCalls": 0,
            "evidenceIds": []
          },
          "qwen": {
            "called": true,
            "model": "qwen3.7-plus",
            "ms": 0
          },
          "requestTraceId": "request-answer-out-of-scope"
        }
      },
      "failed": {
        "id": "answer-1",
        "status": "failed",
        "text": null,
        "evidence": [],
        "version": 1,
        "latestVersion": 1,
        "trace": {
          "autorag": {
            "called": true,
            "ok": false,
            "query": "발주 번호",
            "ms": 20000,
            "hits": 0,
            "toolCalls": 1,
            "evidenceIds": []
          },
          "qwen": {
            "called": true,
            "model": "qwen3.7-plus",
            "ms": 1000
          },
          "requestTraceId": "request-answer-failed"
        },
        "reason": "timeout"
      },
      "stale": {
        "id": "answer-1",
        "status": "ok",
        "text": "PJ-018-PO",
        "evidence": [
          {
            "id": "e1",
            "sourceKind": "file",
            "file": "발주서.docx",
            "locator": "1쪽",
            "snippet": "PJ-018-PO",
            "date": "2026-04-05"
          }
        ],
        "version": 1,
        "latestVersion": 2,
        "trace": {
          "autorag": {
            "called": true,
            "ok": true,
            "query": "발주 번호",
            "ms": 20000,
            "hits": 1,
            "toolCalls": 1,
            "evidenceIds": [
              "e1"
            ]
          },
          "qwen": {
            "called": true,
            "model": "qwen3.7-plus",
            "ms": 1000
          },
          "requestTraceId": "request-answer-stale"
        }
      },
      "index_building": {
        "id": "answer-1",
        "status": "failed",
        "text": null,
        "evidence": [],
        "version": 1,
        "latestVersion": 1,
        "trace": {
          "autorag": {
            "called": false,
            "ok": false,
            "query": "",
            "ms": 0,
            "hits": 0,
            "toolCalls": 0,
            "evidenceIds": []
          },
          "qwen": {
            "called": false,
            "model": "qwen3.7-plus",
            "ms": 0
          },
          "requestTraceId": "request-answer-index-building"
        },
        "reason": "index_building"
      },
      "fallback_non_qa": {
        "id": "answer-1",
        "status": "ok",
        "text": "PJ-018-PO",
        "evidence": [
          {
            "id": "e1",
            "sourceKind": "file",
            "file": "발주서.docx",
            "locator": "1쪽",
            "snippet": "PJ-018-PO",
            "date": "2026-04-05"
          }
        ],
        "version": 1,
        "latestVersion": 1,
        "trace": {
          "autorag": {
            "called": false,
            "ok": false,
            "query": "",
            "ms": 0,
            "hits": 0,
            "toolCalls": 0,
            "evidenceIds": []
          },
          "qwen": {
            "called": true,
            "model": "qwen3.7-plus",
            "ms": 1000
          },
          "fallback": "alternate_search",
          "requestTraceId": "request-answer-fallback-non-qa"
        }
      },
      "answered_v2": {
        "id": "answer-3",
        "status": "ok",
        "text": "유지보수 계약 체결됨",
        "evidence": [
          {
            "id": "e2",
            "sourceKind": "C",
            "snippet": "유지보수 계약 체결됨",
            "itemKey": "extra_maintenance_contract"
          }
        ],
        "version": 2,
        "latestVersion": 2,
        "trace": {
          "autorag": {
            "called": true,
            "ok": true,
            "query": "유지보수 계약 체결 여부",
            "ms": 20000,
            "hits": 1,
            "toolCalls": 1,
            "evidenceIds": [
              "e2"
            ]
          },
          "qwen": {
            "called": true,
            "model": "qwen3.7-plus",
            "ms": 1000
          },
          "requestTraceId": "request-answer-answered-v2"
        }
      },
      "a_authored_inspection": {
        "id": "answer-inspection-v1",
        "status": "ok",
        "text": "2027-01-15 정기 점검, 담당 C",
        "evidence": [
          {
            "id": "e-inspection-a",
            "sourceKind": "A",
            "itemKey": "extra_next_inspection",
            "snippet": "2027-01-15 정기 점검, 담당 C"
          }
        ],
        "version": 1,
        "latestVersion": 1,
        "trace": {
          "autorag": {
            "called": true,
            "ok": true,
            "query": "다음 정기 점검 날짜·담당은?",
            "ms": 20000,
            "hits": 1,
            "toolCalls": 1,
            "evidenceIds": [
              "e-inspection-a"
            ]
          },
          "qwen": {
            "called": true,
            "model": "qwen3.7-plus",
            "ms": 1000
          },
          "requestTraceId": "request-answer-inspection-v1"
        }
      }
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      },
      "not_approved": {
        "error": {
          "code": "NOT_APPROVED",
          "message": "아직 승인된 인수인계서 없음"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "409": {
      "normal": {
        "error": {
          "code": "INVALID_STATE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "503": {
      "normal": {
        "error": {
          "code": "AI_UNAVAILABLE",
          "message": "필수 AI 설정이 없어 작업을 시작할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api17": {
    "200": {
      "normal": {
        "id": "inquiry-1",
        "question": "유지보수 계약 체결 여부",
        "draft": "유지보수 계약 체결 여부를 확인해 주세요.",
        "answerId": "answer-2",
        "status": "open"
      },
      "failed": {
        "status": "failed",
        "reason": "timeout",
        "trace": {
          "autorag": {
            "called": false,
            "ok": false,
            "query": "",
            "ms": 0,
            "hits": 0,
            "toolCalls": 0,
            "evidenceIds": []
          },
          "qwen": {
            "called": true,
            "model": "qwen3.7-plus",
            "ms": 30000
          },
          "requestTraceId": "request-inquiry-failed"
        }
      }
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      },
      "not_approved": {
        "error": {
          "code": "NOT_APPROVED",
          "message": "아직 승인된 인수인계서 없음"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "409": {
      "normal": {
        "error": {
          "code": "INVALID_STATE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "503": {
      "normal": {
        "error": {
          "code": "AI_UNAVAILABLE",
          "message": "필수 AI 설정이 없어 작업을 시작할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api18": {
    "200": {
      "normal": [
        {
          "id": "inquiry-1",
          "question": "유지보수 계약 체결 여부",
          "draft": "유지보수 계약 체결 여부를 확인해 주세요.",
          "answerId": "answer-2",
          "status": "open"
        }
      ],
      "answered": [
        {
          "id": "inquiry-1",
          "question": "유지보수 계약 체결 여부",
          "draft": "유지보수 계약 체결 여부를 확인해 주세요.",
          "answerId": "answer-2",
          "status": "answered",
          "answer": "유지보수 계약 체결됨",
          "answeredAt": "2026-12-10T15:01:00+09:00",
          "version": 2
        }
      ]
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      },
      "not_approved": {
        "error": {
          "code": "NOT_APPROVED",
          "message": "아직 승인된 인수인계서 없음"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api19": {
    "200": {
      "normal": {
        "inquiry": {
          "id": "inquiry-1",
          "question": "유지보수 계약 체결 여부",
          "draft": "유지보수 계약 체결 여부를 확인해 주세요.",
          "answerId": "answer-2",
          "status": "answered",
          "answer": "유지보수 계약 체결됨",
          "answeredAt": "2026-12-10T15:01:00+09:00",
          "version": 2
        },
        "version": {
          "version": 2,
          "approvedAt": "2026-12-10T15:00:00+09:00",
          "cause": "inquiry",
          "markdown": "# PJ-018",
          "items": [
            {
              "key": "po_number",
              "label": "발주 번호",
              "value": "PJ-018-PO",
              "source": {
                "kind": "file",
                "file": "발주서.docx",
                "locator": "1쪽"
              },
              "state": "filled"
            },
            {
              "key": "extra_next_inspection",
              "label": "다음 정기 점검 날짜·담당",
              "value": "2027-01-15 정기 점검, 담당 C",
              "source": {
                "kind": "A"
              },
              "state": "filled"
            },
            {
              "key": "extra_maintenance_contract",
              "label": "유지보수 계약 체결 여부",
              "value": "유지보수 계약 체결됨",
              "source": {
                "kind": "C"
              },
              "state": "filled"
            }
          ],
          "indexStatus": "building",
          "packageStatus": "building",
          "packageUrl": null
        }
      }
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "409": {
      "normal": {
        "error": {
          "code": "INVALID_STATE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api21": {
    "200": {
      "normal": [
        {
          "id": "notice-1",
          "type": "knowledge_updated",
          "version": 2,
          "read": false
        }
      ]
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      },
      "not_approved": {
        "error": {
          "code": "NOT_APPROVED",
          "message": "아직 승인된 인수인계서 없음"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api22": {
    "200": {
      "normal": {
        "ok": true
      }
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "409": {
      "normal": {
        "error": {
          "code": "INVALID_STATE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api24": {
    "200": {
      "normal": [
        {
          "at": "2026-12-10T15:00:00+09:00",
          "role": "C",
          "action": "approve",
          "targetId": "review-1"
        }
      ]
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api25": {
    "200": {
      "normal": {
        "version": 1,
        "approvedAt": "2026-12-10T15:00:00+09:00",
        "cause": "approval",
        "markdown": "# PJ-018",
        "items": [
          {
            "key": "po_number",
            "label": "발주 번호",
            "value": "PJ-018-PO",
            "source": {
              "kind": "file",
              "file": "발주서.docx",
              "locator": "1쪽"
            },
            "state": "filled"
          },
          {
            "key": "extra_next_inspection",
            "label": "다음 정기 점검 날짜·담당",
            "value": "2027-01-15 정기 점검, 담당 C",
            "source": {
              "kind": "A"
            },
            "state": "filled"
          },
          {
            "key": "extra_maintenance_contract",
            "label": "유지보수 계약 체결 여부",
            "value": "모름",
            "source": {
              "kind": "A"
            },
            "state": "unknown"
          }
        ],
        "indexStatus": "ready",
        "packageStatus": "building",
        "packageUrl": null
      }
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "409": {
      "normal": {
        "error": {
          "code": "INVALID_STATE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "503": {
      "normal": {
        "error": {
          "code": "AI_UNAVAILABLE",
          "message": "필수 AI 설정이 없어 작업을 시작할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api26": {
    "200": {
      "normal": {
        "id": "file-1",
        "name": "발주서.docx",
        "type": "docx",
        "stage": "extracted",
        "status": "processing"
      }
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "409": {
      "normal": {
        "error": {
          "code": "INVALID_STATE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "503": {
      "normal": {
        "error": {
          "code": "AI_UNAVAILABLE",
          "message": "필수 AI 설정이 없어 작업을 시작할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api27": {
    "200": {
      "normal": {
        "version": 1,
        "approvedAt": "2026-12-10T15:00:00+09:00",
        "cause": "approval",
        "markdown": "# PJ-018",
        "items": [
          {
            "key": "po_number",
            "label": "발주 번호",
            "value": "PJ-018-PO",
            "source": {
              "kind": "file",
              "file": "발주서.docx",
              "locator": "1쪽"
            },
            "state": "filled"
          },
          {
            "key": "extra_next_inspection",
            "label": "다음 정기 점검 날짜·담당",
            "value": "2027-01-15 정기 점검, 담당 C",
            "source": {
              "kind": "A"
            },
            "state": "filled"
          },
          {
            "key": "extra_maintenance_contract",
            "label": "유지보수 계약 체결 여부",
            "value": "모름",
            "source": {
              "kind": "A"
            },
            "state": "unknown"
          }
        ],
        "indexStatus": "building",
        "packageStatus": "ready",
        "packageUrl": "/api/cases/case-1/package?version=1"
      },
      "package_building": {
        "version": 1,
        "approvedAt": "2026-12-10T15:00:00+09:00",
        "cause": "approval",
        "markdown": "# PJ-018",
        "items": [
          {
            "key": "po_number",
            "label": "발주 번호",
            "value": "PJ-018-PO",
            "source": {
              "kind": "file",
              "file": "발주서.docx",
              "locator": "1쪽"
            },
            "state": "filled"
          },
          {
            "key": "extra_next_inspection",
            "label": "다음 정기 점검 날짜·담당",
            "value": "2027-01-15 정기 점검, 담당 C",
            "source": {
              "kind": "A"
            },
            "state": "filled"
          },
          {
            "key": "extra_maintenance_contract",
            "label": "유지보수 계약 체결 여부",
            "value": "모름",
            "source": {
              "kind": "A"
            },
            "state": "unknown"
          }
        ],
        "indexStatus": "building",
        "packageStatus": "building",
        "packageUrl": null
      }
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "409": {
      "normal": {
        "error": {
          "code": "INVALID_STATE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "503": {
      "normal": {
        "error": {
          "code": "AI_UNAVAILABLE",
          "message": "필수 AI 설정이 없어 작업을 시작할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api06": {
    "200": {
      "normal": [
        {
          "key": "quantity",
          "label": "장비 수량",
          "value": "6",
          "date": "2026-04-05",
          "source": {
            "kind": "file",
            "file": "발주서.docx",
            "locator": "1쪽"
          },
          "previousValue": "5",
          "reason": "장비 한 식 증설",
          "id": "k1",
          "isLatest": true,
          "confirmedByA": true
        }
      ],
      "missing_value": [
        {
          "key": "open_issues",
          "label": "진행 중 이슈·다음 할 일",
          "value": null,
          "date": null,
          "source": {
            "kind": "file",
            "file": "회의록.docx",
            "locator": "1쪽"
          },
          "previousValue": null,
          "reason": null,
          "id": "k2",
          "isLatest": false,
          "confirmedByA": false
        }
      ]
    },
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      },
      "not_approved": {
        "error": {
          "code": "NOT_APPROVED",
          "message": "아직 승인된 인수인계서 없음"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api20": {
    "200": {},
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      },
      "not_approved": {
        "error": {
          "code": "NOT_APPROVED",
          "message": "아직 승인된 인수인계서 없음"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "409": {
      "normal": {
        "error": {
          "code": "INVALID_STATE",
          "message": "요청을 처리할 수 없습니다"
        }
      },
      "package_not_ready": {
        "error": {
          "code": "PACKAGE_NOT_READY",
          "message": "현재 상태에서 실행할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  },
  "api23": {
    "200": {},
    "400": {
      "normal": {
        "error": {
          "code": "BAD_REQUEST",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "403": {
      "normal": {
        "error": {
          "code": "FORBIDDEN_ROLE",
          "message": "요청을 처리할 수 없습니다"
        }
      },
      "not_approved": {
        "error": {
          "code": "NOT_APPROVED",
          "message": "아직 승인된 인수인계서 없음"
        }
      }
    },
    "404": {
      "normal": {
        "error": {
          "code": "NOT_FOUND",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "409": {
      "normal": {
        "error": {
          "code": "INVALID_STATE",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    },
    "default": {
      "normal": {
        "error": {
          "code": "INTERNAL_ERROR",
          "message": "요청을 처리할 수 없습니다"
        }
      }
    }
  }
};
