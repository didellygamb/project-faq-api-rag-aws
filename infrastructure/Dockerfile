# Terraform e AWS CLI ficam juntos no container. As credenciais são
# configuradas depois com `aws configure`, já dentro do container interativo.
FROM hashicorp/terraform:1.11

RUN apk add --no-cache aws-cli bash

WORKDIR /workspace

# A imagem base possui Terraform como entrypoint. Aqui abrimos um shell para
# permitir aws configure e os comandos Terraform na mesma sessão interativa.
ENTRYPOINT ["/bin/sh"]
