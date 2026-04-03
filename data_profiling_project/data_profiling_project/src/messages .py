def create_message(status, message, step):
    return {
        "status": status,
        "message": message,
        "step": step
    }

def missing_file(source):
    return create_message(
        "error",
        f"Missing {source} file. Please upload the file and try again.",
        "upload"
    )

def invalid_format(source):
    return create_message(
        "error",
        f"Invalid file format for {source}. Please upload a CSV or Excel file.",
        "upload"
    )

def missing_field(field):
    return create_message(
        "error",
        f"Missing required field: {field}. Please check your file and try again.",
        "validation"
    )

def merge_success():
    return create_message(
        "success",
        "Datasets merged successfully.",
        "merge"
    )

def merge_warning():
    return create_message(
        "warning",
        "Some records could not be matched during merging. Please review them.",
        "merge"
    )

def export_success():
    return create_message(
        "success",
        "Export completed successfully.",
        "export"
    )
