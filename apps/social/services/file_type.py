
def is_supported_file_type(file_name):
    """
    Check if the file type is supported based on its extension.

    Args:
        file_name (str): The name of the file to check.
    """
    supported_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.mp4', '.mov', '.avi']
    file_extension = file_name.lower().rsplit('.', 1)[-1]
    return f'.{file_extension}' in supported_extensions
