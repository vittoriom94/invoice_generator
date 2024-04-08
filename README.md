# Invoice Generator

This project can be used to generate invoice, add reimbursements and create drafts to send to your customers.

This is built with contractors in mind, which will charger their employer once every month for a fixed sum. 

## Setup
### Environment variables

The following environment variables are needed to configure the project

```
SALARY # Your monthly salary
EMAIL_PASSWORD # Your gmail application password
WKHTMLTOPDF_PATH # wkhtmltopdf library path. This needs to be installed on the running machine

EMPLOYEE_FULL_NAME
EMPLOYEE_ADDRESS
EMPLOYEE_ADDRESS_SECOND_LINE
EMPLOYEE_EMAIL # Your gmail email
EMPLOYEE_VAT_NUMBER # Tax ID or VAT

EMPLOYER_COMPANY
EMPLOYER_NAME
EMPLOYER_ADDRESS
EMPLOYER_ADDRESS_SECOND_LINE
EMPLOYER_EMAIL

EMPLOYEE_COUNTRY
EMPLOYEE_BANK_NAME
EMPLOYEE_BANK_IBAN
EMPLOYEE_BANK_BIC
```

### Running
`docker compose up` will take care of everything.

Then go to `localhost:5000` and create your invoice. All fields are optional. Start and end date will automatically
be assigned to the beginning and end of current month. Invoice date will be today.

### Deployment on remote server
If you want to deploy this on a VPS, you can fork this project and change the required variables in the settings to
deploy this automatically with github actions.

The action will login into your VPS with an SSH key, clone the project and run it with docker.

Required environment variables for Github Actions settings:

```
ARTIFACT_HOST
ARTIFACT_USERNAME
ARTIFACT_SSH_KEY
```