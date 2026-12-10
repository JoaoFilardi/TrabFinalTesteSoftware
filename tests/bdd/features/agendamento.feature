# language: pt
Funcionalidade: Gerenciamento de Agendamentos no AgendaFácil
  Como um cliente do sistema AgendaFácil
  Desejo consultar serviços, verificar horários, agendar e cancelar atendimentos
  Para gerenciar meus agendamentos respeitando todas as regras de negócio

  @sucesso @RF01 @RF02 @RN01 @RN07
  Cenário: Agendamento realizado com sucesso em horário disponível
    Dado que existem serviços cadastrados no sistema
    E que o serviço "Corte de Cabelo" está disponível na data futura padrão às "10:00"
    Quando o cliente "Maria Silva" com contato "(11) 99999-8888" solicita um agendamento para "Corte de Cabelo" na data futura padrão às "10:00"
    Então o sistema deve responder com status HTTP 201
    E o agendamento deve ser confirmado com status "CONFIRMED"
    E o horário das "10:00" não deve mais constar como disponível para "Corte de Cabelo" na data futura padrão

  @falha @regra_negocio @RF02 @RF05 @RN04
  Cenário: Impedir agendamento em horário conflitante considerando a duração do serviço
    Dado que existe um agendamento ativo para o serviço "Corte + Barba" na data futura padrão às "10:00"
    Quando o cliente "João Pedro" com contato "(11) 98888-7777" solicita um agendamento para "Corte de Cabelo" na data futura padrão às "10:30"
    Então o sistema deve responder com status HTTP 409
    E o código de erro retornado deve ser "TIME_SLOT_CONFLICT"
    E a mensagem de erro deve informar que o horário não está disponível

  @sucesso @regra_negocio @RF04 @RN05 @RN06
  Cenário: Cancelar agendamento ativo e liberar o horário correspondente
    Dado que existe um agendamento ativo para o serviço "Corte de Cabelo" na data futura padrão às "14:00"
    Quando o cliente solicita o cancelamento desse agendamento
    Então o sistema deve responder com status HTTP 200
    E o agendamento deve ter o status atualizado para "CANCELLED"
    E o horário das "14:00" deve voltar a ficar disponível para "Corte de Cabelo" na data futura padrão
    E outro cliente deve conseguir realizar um novo agendamento às "14:00" na data futura padrão

  @falha @regra_negocio @RF02 @RN03
  Cenário: Impedir agendamento para data passada
    Dado que existem serviços cadastrados no sistema
    Quando o cliente "Lucas Lima" com contato "lucas@email.com" solicita um agendamento para "Barba Completa" em uma data passada às "11:00"
    Então o sistema deve responder com status HTTP 400
    E o código de erro retornado deve ser "PAST_DATE_NOT_ALLOWED"

  @falha @regra_negocio @RF02 @RN02
  Cenário: Impedir agendamento para serviço inexistente
    Dado que existem serviços cadastrados no sistema
    Quando o cliente "Carla Souza" com contato "carla@email.com" solicita um agendamento para o serviço de ID 999 na data futura padrão às "15:00"
    Então o sistema deve responder com status HTTP 404
    E o código de erro retornado deve ser "SERVICE_NOT_FOUND"

  @falha @regra_negocio @RF04 @RN05
  Cenário: Impedir cancelamento de um agendamento já cancelado
    Dado que existe um agendamento já cancelado para o serviço "Corte de Cabelo" na data futura padrão às "16:00"
    Quando o cliente solicita o cancelamento desse agendamento
    Então o sistema deve responder com status HTTP 409
    E o código de erro retornado deve ser "APPOINTMENT_ALREADY_CANCELLED"
