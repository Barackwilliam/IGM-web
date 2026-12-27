def add_service_errors(form, error):
    """Weka makosa ya service kwenye fields zake; yasiyo na field yanakaa juu ya form."""
    by_field = getattr(error, "error_dict", None) or {None: error.error_list}
    for field, errors in by_field.items():
        form.add_error(field if field in form.fields else None, errors)
